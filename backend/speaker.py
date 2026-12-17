import torch
import numpy as np
import sounddevice as sd
import unicodedata

from time import perf_counter
from transformers import VitsModel, VitsTokenizer
from scipy.io.wavfile import write
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

AUDIO_PATH = BASE_DIR / "audio" / "response.wav"

DEVICE = "cpu"


MODEL_IDS = {
    "ur": "facebook/mms-tts-urd-script_arabic",
    "en": "facebook/mms-tts-eng"
}


models = {}


def load_model(language):

    language = language if language in MODEL_IDS else "ur"

    if language in models:
        return models[language]

    print(f"Loading {language} TTS model...")

    model_id = MODEL_IDS[language]

    tokenizer = VitsTokenizer.from_pretrained(
        model_id
    )

    model = VitsModel.from_pretrained(
        model_id
    ).to(DEVICE)

    model.eval()

    models[language] = (
        tokenizer,
        model
    )

    print(f"{language} TTS model ready!")

    return models[language]

def clean_text(text):

    text = unicodedata.normalize("NFC", text)

    text = "".join(
        char
        for char in text
        if unicodedata.category(char)[0]
        in ("L", "M", "N", "P", "Z")
        or char.isspace()
    )

    return " ".join(text.split())

def synthesize(text, language="ur"):

    text = clean_text(text)

    if not text or not any(
        char.isalnum() for char in text
    ):
        return None, None

    tokenizer, model = load_model(language)

    start = perf_counter()

    inputs = tokenizer(
        text,
        return_tensors="pt"
    ).to(DEVICE)

    if inputs["input_ids"].numel() == 0:
        return None, None

    with torch.inference_mode():

        output = model(**inputs).waveform

    audio = (
        output.squeeze()
        .cpu()
        .numpy()
        .astype(np.float32)
    )

    sample_rate = model.config.sampling_rate

    print(
        f"TTS latency: "
        f"{perf_counter() - start:.2f}s"
    )

    return audio, sample_rate


def play_audio(audio, sample_rate):

    print("Speaking...")

    sd.play(audio, sample_rate)

    sd.wait()


def speak(text, language="ur"):

    if not text.strip():
        return False

    try:

        audio, sample_rate = synthesize(
            text,
            language
        )
        if audio is None:
            return False

        AUDIO_PATH.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        write(
            str(AUDIO_PATH),
            sample_rate,
            audio
        )

        play_audio(audio, sample_rate)

        return True

    except Exception as exc:

        print("TTS error:", exc)

        return False


def warmup():

    load_model("ur")

    load_model("en")


def play_interruptible(
    audio,
    sample_rate,
    cancel_event
):

    chunk_size = int(
        sample_rate * 0.03
    )

    audio = np.asarray(
        audio,
        dtype=np.float32
    ).reshape(-1, 1)

    with sd.OutputStream(
        samplerate=sample_rate,
        channels=1,
        dtype="float32",
        blocksize=chunk_size
    ) as stream:

        for index in range(
            0,
            len(audio),
            chunk_size
        ):

            if cancel_event.is_set():

                stream.abort()

                print("Speech interrupted!")

                return False

            chunk = audio[
                index:index + chunk_size
            ]

            stream.write(chunk)

    return True