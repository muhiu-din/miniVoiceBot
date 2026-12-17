import torch
import sounddevice as sd
import numpy as np

from transformers import VitsModel, VitsTokenizer
from scipy.io.wavfile import write
from time import perf_counter
from pathlib import Path


MODEL_ID = "facebook/mms-tts-urd-script_arabic"

BASE_DIR = Path(__file__).resolve().parent.parent

AUDIO_PATH = BASE_DIR / "audio" / "local_response.wav"

DEVICE = "cpu"


print("Loading Urdu TTS model...")

tokenizer = VitsTokenizer.from_pretrained(
    MODEL_ID
)

model = VitsModel.from_pretrained(
    MODEL_ID
).to(DEVICE)

model.eval()

SAMPLE_RATE = model.config.sampling_rate

print("Model ready!")
print("Sample rate:", SAMPLE_RATE)

print(
    "Parameters:",
    sum(p.numel() for p in model.parameters())
)


def speak(text):

    start = perf_counter()

    inputs = tokenizer(
        text,
        return_tensors="pt"
    ).to(DEVICE)

    with torch.inference_mode():

        output = model(**inputs).waveform

    audio = (
        output.squeeze()
        .cpu()
        .numpy()
        .astype(np.float32)
    )

    print(
        f"Synthesis latency: "
        f"{perf_counter() - start:.2f}s"
    )

    print(
        f"Audio duration: "
        f"{len(audio) / SAMPLE_RATE:.2f}s"
    )

    write(
        str(AUDIO_PATH),
        SAMPLE_RATE,
        audio
    )

    print("Speaking...")

    sd.play(audio, SAMPLE_RATE)

    sd.wait()


if __name__ == "__main__":

    while True:

        text = input("\nUrdu: ").strip()

        if text.lower() in ["exit", "quit"]:
            break

        if text:
            speak(text)