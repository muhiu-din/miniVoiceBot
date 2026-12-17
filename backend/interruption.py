import numpy as np
import sounddevice as sd

from collections import deque
from threading import Event
from scipy.io.wavfile import write
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

AUDIO_PATH = BASE_DIR / "audio" / "interruption.wav"

SAMPLE_RATE = 16000
CHUNK_SIZE = 480

THRESHOLD = 0.012

SPEECH_CHUNKS = 6
SILENCE_CHUNKS = 50
MAX_CHUNKS = 833

PRE_BUFFER_CHUNKS = 25


class InterruptionMonitor:

    def __init__(self, cancel_event):

        self.cancel_event = cancel_event
        self.finished = Event()

        self.pre_buffer = deque(
            maxlen=PRE_BUFFER_CHUNKS
        )

        self.frames = []

        self.speech_count = 0
        self.silence_count = 0

        self.interrupted = False
        self.trigger_rms = 0.0

        self.stream = None


    def callback(self, indata, frames, time_info, status):

        if self.finished.is_set():
            return

        chunk = indata[:, 0].copy()

        rms = float(
            np.sqrt(np.mean(chunk ** 2))
        )

        speech = rms > THRESHOLD

        if not self.interrupted:

            self.pre_buffer.append(chunk)

            if speech:
                self.speech_count += 1
            else:
                self.speech_count = 0

            if self.speech_count >= SPEECH_CHUNKS:

                self.trigger_rms = rms

                self.interrupted = True

                self.frames.extend(
                    self.pre_buffer
                )

                self.cancel_event.set()

        else:

            self.frames.append(chunk)

            if speech:
                self.silence_count = 0
            else:
                self.silence_count += 1

            if (
                self.silence_count >= SILENCE_CHUNKS
                or len(self.frames) >= MAX_CHUNKS
            ):

                self.finished.set()


    def start(self):

        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            blocksize=CHUNK_SIZE,
            device=2,
            dtype="float32",
            callback=self.callback
        )

        self.stream.start()


    def stop(self):

        if self.stream is not None:

            self.stream.stop()
            self.stream.close()

            self.stream = None


    def save_audio(self):

        if not self.frames:
            return None

        print(
            f"Microphone interruption: "
            f"RMS={self.trigger_rms:.4f}"
        )

        audio = np.concatenate(
            self.frames
        )

        duration = len(audio) / SAMPLE_RATE

        print(
            f"Interrupted speech duration: "
            f"{duration:.2f}s"
        )

        audio = (
            np.clip(audio, -1, 1) * 32767
        ).astype(np.int16)

        AUDIO_PATH.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        write(
            str(AUDIO_PATH),
            SAMPLE_RATE,
            audio
        )

        print("Interruption audio saved.")

        return str(AUDIO_PATH)