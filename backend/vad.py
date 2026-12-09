import torch

from silero_vad import load_silero_vad

SAMPLE_RATE = 16000
CHUNK_SIZE = 512
THRESHOLD = 0.5

vad_model = load_silero_vad()


def detect_speech(audio_chunk):

    audio_tensor = torch.from_numpy(
        audio_chunk
    ).float().flatten()

    with torch.inference_mode():

        probability = vad_model(
            audio_tensor,
            SAMPLE_RATE
        ).item()

    return probability >= THRESHOLD


def reset_vad():
    vad_model.reset_states()
    