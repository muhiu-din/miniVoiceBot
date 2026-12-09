import asyncio
import json

from pathlib import Path
from threading import Event

from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect
)

from starlette.concurrency import run_in_threadpool

from transcriber import transcribe_audio
from conversation import chat, history
from cancellation import GenerationCancelled


app = FastAPI()

session_lock = asyncio.Lock()

INPUT_PATH = Path("audio/browser_input.wav")


@app.get("/")
def health_check():

    return {"status": "MiniVoiceBot is running"}


async def process_audio(
    websocket,
    audio_bytes,
    cancel_event
):

    try:

        INPUT_PATH.write_bytes(audio_bytes)

        await websocket.send_json({
            "type": "status",
            "status": "transcribing"
        })

        user_text = await run_in_threadpool(
            transcribe_audio,
            str(INPUT_PATH)
        )

        if cancel_event.is_set():
            raise GenerationCancelled()

        await websocket.send_json({
            "type": "transcription",
            "text": user_text
        })

        if not user_text.strip():
            return

        await websocket.send_json({
            "type": "status",
            "status": "thinking"
        })

        response, audio_path = await run_in_threadpool(
            chat,
            user_text,
            cancel_event
        )

        if cancel_event.is_set():
            raise GenerationCancelled()

        await websocket.send_json({
            "type": "response",
            "text": response
        })

        await websocket.send_bytes(
            Path(audio_path).read_bytes()
        )

    except GenerationCancelled:

        print("GENERATION CANCELLED!", flush=True)

        await websocket.send_json({
        "type": "cancelled"
    })

    except Exception as error:

        print("Processing error:", error)

        await websocket.send_json({
            "type": "error",
            "message": "Voice processing failed"
        })

    finally:

        await websocket.send_json({
            "type": "status",
            "status": "idle"
        })


@app.websocket("/voice")
async def voice_endpoint(websocket: WebSocket):

    await websocket.accept()

    if session_lock.locked():

        await websocket.close(code=1013)
        return

    async with session_lock:

        history.clear()

        generation_task = None
        cancel_event = Event()

        try:

            while True:

                message = await websocket.receive()

                if message["type"] == "websocket.disconnect":
                    break

                text = message.get("text")

                if text is not None:

                    data = json.loads(text)

                    if data.get("type") == "interrupt":
                        print("INTERRUPTION RECEIVED!", flush=True)

                        cancel_event.set()

                    continue

                audio = message.get("bytes")

                if audio is None:
                    continue

                if len(audio) > 10 * 1024 * 1024:

                    await websocket.close(code=1009)
                    break

                if (
                    generation_task is not None
                    and not generation_task.done()
                ):

                    cancel_event.set()

                    await generation_task

                cancel_event = Event()

                generation_task = asyncio.create_task(
                    process_audio(
                        websocket,
                        audio,
                        cancel_event
                    )
                )

        except WebSocketDisconnect:

            print("Client disconnected")

        finally:

            cancel_event.set()

            if generation_task is not None:

                try:
                    await generation_task
                except Exception:
                    pass

            history.clear()