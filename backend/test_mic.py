import sounddevice as sd
import numpy as np

from time import sleep


print("Default devices:", sd.default.device)

print(sd.query_devices())


def callback(indata, frames, time_info, status):

    rms = np.sqrt(
        np.mean(indata ** 2)
    )

    peak = np.max(
        np.abs(indata)
    )

    print(
        f"RMS: {rms:.5f} | "
        f"Peak: {peak:.5f}"
    )


print("Speak into your microphone...")

with sd.InputStream(
    samplerate=16000,
    device=2,
    channels=1,
    dtype="float32",
    blocksize=1600,
    callback=callback
):

    while True:
        sleep(0.1)