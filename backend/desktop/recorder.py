import sounddevice as sd
import numpy as np

from collections import deque
from scipy.io.wavfile import write

from pathlib import Path
from .vad import (
    detect_speech,
    reset_vad,
    SAMPLE_RATE,
    CHUNK_SIZE
)

SILENCE_DURATION = 1.5
MAX_DURATION = 30

SILENCE_CHUNKS = int(
    SILENCE_DURATION * SAMPLE_RATE / CHUNK_SIZE
)

MAX_CHUNKS = int(
    MAX_DURATION * SAMPLE_RATE / CHUNK_SIZE
)


INPUT_PATH = Path(__file__).resolve().parents[2] / "audio" / "input.wav"


def record_audio(
    interrupt_event=None,
    output_path=INPUT_PATH
):

    reset_vad()

    frames = []

    pre_buffer = deque(maxlen=10)

    speaking = False
    silence_count = 0

    print("Waiting for speech...")

    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=CHUNK_SIZE
    ) as stream:

        while True:

            chunk, overflowed = stream.read(
                CHUNK_SIZE
            )

            if overflowed:
                print("Audio buffer overflow")

            is_speech = detect_speech(chunk)

            if not speaking:

                pre_buffer.append(chunk.copy())

                if not is_speech:
                    continue

                speaking = True
                if interrupt_event is not None:
                    interrupt_event.set()

                frames.extend(pre_buffer)
                pre_buffer.clear()

                print("Speech detected!")

            else:

                frames.append(chunk.copy())

            if is_speech:
                silence_count = 0
            else:
                silence_count += 1

            if silence_count >= SILENCE_CHUNKS:
                print("Speech ended.")
                break

            if len(frames) >= MAX_CHUNKS:
                print("Maximum duration reached.")
                break

    audio = np.concatenate(frames, axis=0)

    write(
        output_path,
        SAMPLE_RATE,
        audio
    )

    return audio


if __name__ == "__main__":
    record_audio()