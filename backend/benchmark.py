from time import perf_counter

import torch
import soundfile as sf

from transcriber import transcribe_audio
from conversation import chat


def synchronize():

    if torch.cuda.is_available():
        torch.cuda.synchronize()


def benchmark():

    start = perf_counter()

    user_text = transcribe_audio(
        "audio/input.wav"
    )

    transcription_time = perf_counter() - start

    print("You:", user_text)

    synchronize()

    start = perf_counter()

    response, audio_path = chat(user_text)

    synchronize()

    generation_time = perf_counter() - start

    audio, sample_rate = sf.read(audio_path)

    audio_duration = len(audio) / sample_rate

    total_latency = (
        transcription_time + generation_time
    )

    print("\nAI:", response)

    print("\n--- Performance ---")

    print(f"Whisper: {transcription_time:.2f}s")
    print(f"Omni: {generation_time:.2f}s")
    print(f"Audio duration: {audio_duration:.2f}s")
    print(f"Response latency: {total_latency:.2f}s")

    if audio_duration > 0:

        rtf = generation_time / audio_duration

        print(f"Real-time factor: {rtf:.2f}")

    if torch.cuda.is_available():

        memory = torch.cuda.max_memory_allocated()

        print(f"Peak VRAM: {memory / 1024**3:.2f} GB")


if __name__ == "__main__":
    benchmark()