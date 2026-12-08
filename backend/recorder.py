import sounddevice as sd
from scipy.io.wavfile import write

SAMPLE_RATE = 16000
DURATION = 5


def record_audio():

    print("Listening...")

    audio = sd.rec(
        int(DURATION * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="int16"
    )

    sd.wait()

    write("audio/input.wav", SAMPLE_RATE, audio)

    print("Recording saved!")

    return audio


if __name__ == "__main__":
    audio = record_audio()

    print(audio.shape)
    print(audio[:10])