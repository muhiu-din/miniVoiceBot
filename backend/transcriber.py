from faster_whisper import WhisperModel

MODEL_SIZE = "base"

model = WhisperModel(
    MODEL_SIZE,
    device="cpu",
    compute_type="int8"
)


def transcribe_audio(audio_path):

    segments, info = model.transcribe(
        audio_path,
        beam_size=1
    )

    text = ""

    for segment in segments:
        text += segment.text + " "


    return text.strip()


if __name__ == "__main__":

    text = transcribe_audio("audio/input.wav")

    print("Transcription:", text)