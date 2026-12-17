import asyncio
import json
import base64
import websockets

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

AUDIO_PATH = BASE_DIR / "audio" / "input.wav"

URL = "ws://127.0.0.1:8000/ws"


async def test():

    async with websockets.connect(
        URL,
        max_size=20 * 1024 * 1024
    ) as websocket:

        print(await websocket.recv())

        await websocket.send(
            AUDIO_PATH.read_bytes()
        )

        index = 0

        while True:

            message = json.loads(
                await websocket.recv()
            )

            event_type = message["type"]

            if event_type == "audio":

                index += 1

                path = (
                    BASE_DIR
                    / "audio"
                    / f"ws_response_{index}.wav"
                )

                path.write_bytes(
                    base64.b64decode(
                        message["audio"]
                    )
                )

                print("Audio saved:", path)

            else:

                print(message)

            if event_type in [
                "done",
                "error",
                "no_speech"
            ]:

                break


asyncio.run(test())