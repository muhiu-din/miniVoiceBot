import asyncio
import logging
from database import init_db
import csr
from company_api import init_companies, router as company_router

import json
import time

from ws_auth import (
    authenticate_websocket,
    refresh_websocket_auth
)
from auth import get_current_user
from contextlib import asynccontextmanager
from threading import Event
from time import perf_counter

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    HTTPException,
    Depends
)

from fastapi.middleware.cors import CORSMiddleware

from translation_client import (
    start_translator,
    stop_translator,
    translator_enabled
)

from speaker import warmup

from conversation import clear_history

from voice_service import process_audio


# ============================
# CONFIGURATION
# ============================

MAX_AUDIO_BYTES = 10 * 1024 * 1024

connection_lock = asyncio.Lock()

logger = logging.getLogger("uvicorn.error")


# ============================
# APPLICATION LIFESPAN
# ============================

@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Initializing VoiceBot...")

    try:

        await asyncio.to_thread(
            init_db
        )

        await asyncio.to_thread(init_companies)
        await asyncio.to_thread(csr.init_desk)

        if translator_enabled():
            await asyncio.to_thread(
                start_translator
            )

        await asyncio.to_thread(
            warmup
        )

        print("VoiceBot API ready!")

        yield

    finally:

        await asyncio.to_thread(
            stop_translator
        )

        print("VoiceBot API stopped.")


app = FastAPI(

    title="CSRvoiceBot API",

    lifespan=lifespan
)

app.include_router(csr.portal)
app.include_router(company_router)
app.include_router(csr.router)




# ============================
# CORS
# ============================

app.add_middleware(

    CORSMiddleware,

    allow_origins=[

        "http://localhost:3000",
        "https://mini-voice-bot.vercel.app",

        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001"
    ],

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"]
)


# ============================
# HEALTH ENDPOINT
# ============================

@app.get("/health")
async def health():

    return {

        "status": "ready",

        "model": "Qwen3-4B-Instruct-2507",

        "languages": ["ur", "en"],

        "local_inference": True,

        "busy": connection_lock.locked()
    }


@app.get("/me")
def me(
    user: dict = Depends(get_current_user)
):

    return {

        "authenticated": True,

        "user_id": user["user_id"],

        "session_id": user["session_id"]
    }


# ============================
# WEBSOCKET
# ============================

@app.websocket("/ws/auth-test")
async def websocket_auth_test(websocket: WebSocket):
    user = await authenticate_websocket(websocket)
    if user is None:
        return
    try:
        while not user.is_expired():
            message = await asyncio.wait_for(
                websocket.receive_json(), timeout=max(0, user.expires_at - time.time())
            )
            if user.is_expired() or not isinstance(message, dict):
                break
            if message.get("type") == "reauth":
                await refresh_websocket_auth(user, message.get("token"))
                await websocket.send_json({"type": "reauthenticated", "expires_at": user.expires_at})
            elif message.get("type") == "ping":
                await websocket.send_json({"type": "pong", "user_id": user.user_id})
    except WebSocketDisconnect:
        return
    except (asyncio.TimeoutError, HTTPException, ValueError, TypeError, KeyError):
        pass
    try:
        await websocket.close(code=1008)
    except (RuntimeError, OSError, WebSocketDisconnect):
        pass


@app.websocket("/ws")
async def voice_websocket(
    websocket: WebSocket
):

    user = await authenticate_websocket(websocket)
    if user is None:
        return

    tenant_id = user.user_id
    company = websocket.query_params.get("company")
    call = {}
    try:
        customer = await asyncio.to_thread(csr.authorize_support, company, {"user_id": tenant_id})
        if customer:
            call["id"] = websocket.query_params.get("call")
            await asyncio.to_thread(csr.own_call, company, tenant_id, call["id"])
    except HTTPException:
        await websocket.close(code=4403)
        return


    # Only one active inference session

    if connection_lock.locked():

        await websocket.send_json({

            "type": "busy",

            "message": (
                "VoiceBot is already in use."
            )
        })

        await websocket.close(
            code=1013
        )

        return


    async with connection_lock:

        print("Authenticated voice client connected")

        clear_history(tenant_id)


        active_task = None
        selected_language = "bilingual"

        cancel_event = Event()

        send_lock = asyncio.Lock()

        disconnected = False

        async def expire_connection():
            nonlocal disconnected
            async with send_lock:
                if disconnected:
                    return
                disconnected = True
                cancel_event.set()
                try:
                    await websocket.close(code=1008)
                except (WebSocketDisconnect, RuntimeError, OSError):
                    pass

        async def watch_expiration():
            while not disconnected:
                if user.is_expired():
                    await expire_connection()
                    return
                await asyncio.sleep(min(0.25, max(0, user.expires_at - time.time())))


        # ============================
        # SAFE EVENT TRANSMISSION
        # ============================

        async def send_event(event):

            nonlocal disconnected

            if disconnected:

                return False


            async with send_lock:

                if disconnected or user.is_expired():
                    cancel_event.set()
                    return False


                try:

                    await websocket.send_json(
                        event
                    )

                    return True


                except (
                    WebSocketDisconnect,
                    RuntimeError,
                    OSError
                ):

                    disconnected = True

                    cancel_event.set()

                    return False


        # ============================
        # RUN INFERENCE TURN
        # ============================

        async def run_turn(
            audio_bytes,
            turn_cancel,
            preferred_language
        ):

            started = perf_counter()

            iterator = None

            terminal_event = None


            try:

                iterator = iter(

                    process_audio(

                        audio_bytes,

                        turn_cancel,
                        tenant_id=tenant_id,
                        preferred_language=preferred_language,
                        company=company, call=call, customer=customer
                    )
                )


                while not turn_cancel.is_set():

                    event = await asyncio.to_thread(

                        next,

                        iterator,

                        None
                    )


                    if event is None:

                        break


                    event_type = event.get(
                        "type"
                    )


                    # Defer terminal events until
                    # the generator has closed.

                    if event_type in (

                        "done",

                        "no_speech",

                        "error"
                    ):

                        terminal_event = event

                        break


                    if turn_cancel.is_set():

                        break


                    delivered = await send_event(
                        event
                    )


                    if not delivered:

                        turn_cancel.set()

                        break


            except Exception as exc:

                logger.exception(
                    "Voice inference failed"
                )


                terminal_event = {

                    "type": "error",

                    "message": "Voice inference failed"
                }


            finally:

                # Close the iterator before
                # releasing the inference turn.

                if iterator is not None:

                    try:

                        await asyncio.to_thread(
                            iterator.close
                        )


                    except Exception as exc:

                        logger.exception(
                            "Generator cleanup failed"
                        )

                        terminal_event = {

                            "type": "error",

                            "message": "Voice inference failed"
                        }


                cancelled = turn_cancel.is_set()


                elapsed = round(

                    perf_counter() - started,

                    2
                )


                # Guarantee terminal event,
                # including early cancellation.

                if cancelled:

                    terminal_event = {

                        "type": "done",

                        "cancelled": True,

                        "latency": elapsed
                    }


                elif terminal_event is None:

                    terminal_event = {

                        "type": "done",

                        "cancelled": False,

                        "latency": elapsed
                    }


                elif (
                    terminal_event.get("type")
                    == "done"
                ):

                    terminal_event["cancelled"] = (
                        False
                    )

                    terminal_event["latency"] = (
                        elapsed
                    )


                if not disconnected:

                    await send_event(
                        terminal_event
                    )


                print(

                    "Turn finished:",

                    terminal_event
                )


        # ============================
        # CANCEL CURRENT TURN
        # ============================

        async def stop_active_turn():

            nonlocal active_task


            if active_task is None:

                return


            cancel_event.set()


            await asyncio.gather(

                active_task,

                return_exceptions=True
            )


            active_task = None


        # ============================
        # CONNECTION READY
        # ============================

        expiry_task = asyncio.create_task(watch_expiration())

        try:

            await send_event({

                "type": "status",

                "status": "ready"
            })


            # ============================
            # RECEIVE LOOP
            # ============================

            while not disconnected:

                remaining = user.expires_at - time.time()
                if remaining <= 0:
                    await expire_connection()
                    break
                message = await asyncio.wait_for(websocket.receive(), timeout=remaining)
                if disconnected or user.is_expired():
                    await expire_connection()
                    break


                if (
                    message["type"]
                    == "websocket.disconnect"
                ):

                    break


                audio_bytes = message.get(
                    "bytes"
                )

                command = message.get(
                    "text"
                )


                # ============================
                # AUDIO MESSAGE
                # ============================

                if audio_bytes is not None:

                    if not audio_bytes:

                        await send_event({

                            "type": "error",

                            "message": "Empty audio"
                        })

                        continue


                    if (
                        len(audio_bytes)
                        > MAX_AUDIO_BYTES
                    ):

                        await send_event({

                            "type": "error",

                            "message": "Audio too large"
                        })

                        continue


                    # Previous inference must
                    # completely finish.

                    if active_task is not None:

                        if not active_task.done():

                            await stop_active_turn()

                        else:

                            await asyncio.gather(

                                active_task,

                                return_exceptions=True
                            )

                            active_task = None


                    if disconnected or user.is_expired():
                        await expire_connection()
                        break


                    # Fresh cancellation event
                    # for every inference turn.

                    cancel_event = Event()


                    print(

                        "Audio received:",

                        len(audio_bytes),

                        "bytes"
                    )


                    active_task = asyncio.create_task(

                        run_turn(

                            audio_bytes,

                            cancel_event,
                            selected_language
                        )
                    )


                # ============================
                # COMMAND MESSAGE
                # ============================

                elif command is not None:

                    command = command.strip()

                    # Authentication control messages are JSON.
                    if command.startswith("{"):
                        control = json.loads(command)
                        if not isinstance(control, dict):
                            raise ValueError("Invalid control message")
                        if control.get("type") == "language":
                            requested_language = control.get("language")
                            if requested_language not in (None, "bilingual", "auto", "ur", "en"):
                                await send_event({
                                    "type": "error",
                                    "message": "Unknown recognition language"
                                })
                                continue
                            selected_language = requested_language
                            await send_event({
                                "type": "language_selected",
                                "language": selected_language
                            })
                            continue
                        if control.get("type") != "reauth":
                            raise ValueError("Invalid control message")
                        await refresh_websocket_auth(user, control.get("token"))
                        if disconnected or user.is_expired():
                            await expire_connection()
                            break
                        await send_event({
                            "type": "reauthenticated",
                            "expires_at": user.expires_at
                        })
                        continue


                    # Interrupt

                    if command == "interrupt":

                        cancel_event.set()


                        print(
                            "Cancellation requested"
                        )


                        await send_event({

                            "type": "interrupted"
                        })


                    # Clear history

                    elif command == "clear":
                        if customer:
                            await send_event({"type": "error", "message": "Start a new conversation instead."})
                            continue
                        await stop_active_turn()


                        call = {}
                        clear_history(tenant_id)


                        cancel_event = Event()


                        await send_event({

                            "type": "history_cleared"
                        })


                    # Optional heartbeat

                    elif command == "ping":

                        await send_event({

                            "type": "pong"
                        })


                    else:

                        logger.warning(

                            "Unknown command: %s",

                            command
                        )


        except (asyncio.TimeoutError, HTTPException, ValueError, TypeError, KeyError):
            await expire_connection()

        except WebSocketDisconnect:

            print(
                "WebSocket disconnected"
            )


        except Exception:

            logger.exception(
                "WebSocket connection failed"
            )


        finally:

            disconnected = True
            expiry_task.cancel()
            await asyncio.gather(expiry_task, return_exceptions=True)

            cancel_event.set()


            if active_task is not None:

                await asyncio.gather(

                    active_task,

                    return_exceptions=True
                )


            clear_history(tenant_id)


            print(
                "WebSocket session released"
            )
