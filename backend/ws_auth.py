import asyncio
import time

from dataclasses import dataclass

from fastapi import (
    WebSocket,
    HTTPException,
    WebSocketDisconnect
)

from auth import (
    verify_token,
    AUTHORIZED_PARTIES
)


AUTH_TIMEOUT = 10


# ============================
# AUTHENTICATED USER
# ============================

@dataclass
class WebSocketUser:

    user_id: str

    session_id: str

    expires_at: int


    def is_expired(self):

        return time.time() >= self.expires_at


# ============================
# INITIAL AUTHENTICATION
# ============================

async def authenticate_websocket(
    websocket: WebSocket
):

    origin = websocket.headers.get("origin")

    if origin not in AUTHORIZED_PARTIES:

        await websocket.close(code=1008)

        return None


    await websocket.accept()


    try:

        message = await asyncio.wait_for(

            websocket.receive_json(),

            timeout=AUTH_TIMEOUT
        )


        if not isinstance(message, dict):

            raise ValueError("Invalid message")


        if message.get("type") != "auth":

            raise ValueError(
                "Authentication required"
            )


        token = message.get("token")


        if not isinstance(token, str) or not token:

            raise ValueError("Missing token")


        payload = await asyncio.to_thread(

            verify_token,

            token
        )


        user = WebSocketUser(

            user_id=payload["sub"],

            session_id=payload["sid"],

            expires_at=payload["exp"]
        )


        if user.is_expired():

            raise ValueError("Token expired")


        await websocket.send_json({

            "type": "authenticated",

            "user_id": user.user_id,

            "expires_at": user.expires_at
        })


        return user


    except WebSocketDisconnect:

        return None


    except (
        HTTPException,
        asyncio.TimeoutError,
        ValueError,
        KeyError,
        TypeError
    ):

        try:

            await websocket.send_json({

                "type": "auth_error",

                "message": "Authentication failed"
            })

            await websocket.close(code=1008)

        except (
            WebSocketDisconnect,
            RuntimeError,
            OSError
        ):

            pass


        return None


# ============================
# REFRESH AUTHENTICATION
# ============================

async def refresh_websocket_auth(

    user: WebSocketUser,

    token: str

):

    if user.is_expired():

        raise ValueError("Session expired")


    if not isinstance(token, str) or not token:

        raise ValueError("Missing token")


    payload = await asyncio.to_thread(

        verify_token,

        token
    )


    # Prevent switching tenant identity

    if payload["sub"] != user.user_id:

        raise ValueError("User identity mismatch")


    # Prevent switching session identity

    if payload["sid"] != user.session_id:

        raise ValueError("Session identity mismatch")


    # Reject expired tokens

    if payload["exp"] <= time.time():

        raise ValueError("Token expired")


    if user.is_expired():

        raise ValueError("Session expired during refresh")


    # Extend authentication lifetime

    user.expires_at = payload["exp"]


    return user