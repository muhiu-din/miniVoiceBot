import sounddevice as sd
import soundfile as sf

from threading import Event

PLAYBACK_CHUNK = 1024


def play_audio(audio_path, interrupt_event=None):

    if interrupt_event is None:
        interrupt_event = Event()

    audio, sample_rate = sf.read(
        audio_path,
        dtype="float32",
        always_2d=True
    )

    with sd.OutputStream(
        samplerate=sample_rate,
        channels=audio.shape[1],
        dtype="float32",
        blocksize=PLAYBACK_CHUNK,
        latency="low"
    ) as stream:

        for i in range(0, len(audio), PLAYBACK_CHUNK):

            if interrupt_event.is_set():

                stream.abort()

                print("Playback interrupted!")

                return

            chunk = audio[i:i + PLAYBACK_CHUNK]

            stream.write(chunk)


if __name__ == "__main__":
    play_audio("audio/output.wav")