import asyncio
import json

from pathlib import Path
import websockets


async def test():

    uri = "ws://localhost:8000/voice"

    async with websockets.connect(
        uri,
        max_size=10 * 1024 * 1024
    ) as websocket:

        audio = Path("audio/input.wav").read_bytes()

        await websocket.send(audio)

        while True:

            message = await websocket.recv()

            if isinstance(message, bytes):

                Path("audio/test_output.wav").write_bytes(
                    message
                )

                print("Audio received!")

                break

            data = json.loads(message)

            print(data)

            if data.get("type") == "error":
                break

            if (
                data.get("type") == "status"
                and data.get("status") == "idle"
            ):
                break


asyncio.run(test())