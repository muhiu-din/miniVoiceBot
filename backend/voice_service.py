import io
import tempfile
import base64

from pathlib import Path
from scipy.io.wavfile import write
from time import perf_counter

from transcriber import transcribe_audio
from conversation import stream_chat
from speaker import synthesize


def process_audio(
    audio_bytes,
    cancel_event,
    tenant_id=None,
    preferred_language=None
):

    start = perf_counter()

    with tempfile.NamedTemporaryFile(
        suffix=".wav",
        delete=False
    ) as file:

        file.write(audio_bytes)

        audio_path = Path(file.name)

    try:

        user_text, language = transcribe_audio(
            str(audio_path),
            preferred_language=preferred_language
        )

    finally:

        audio_path.unlink(missing_ok=True)

    if cancel_event.is_set():
        return

    if not user_text.strip():

        yield {
            "type": "no_speech"
        }

        return

    yield {
        "type": "transcript",
        "text": user_text,
        "language": language
    }

    yield {
        "type": "status",
        "status": "thinking"
    }

    for sentence in stream_chat(
        user_text,
        language,
        cancel_event,
        tenant_id=tenant_id
    ):

        if cancel_event.is_set():
            break

        yield {
            "type": "text",
            "text": sentence,
            "language": language
        }

        try:

            audio, sample_rate = synthesize(
        sentence,
        language
    )

        except Exception as exc:

            print("TTS sentence skipped:", exc)

            continue

        if audio is None:
            continue

        if cancel_event.is_set():
            break

        buffer = io.BytesIO()

        write(
            buffer,
            sample_rate,
            audio
        )

        encoded_audio = base64.b64encode(
            buffer.getvalue()
        ).decode("ascii")

        yield {
            "type": "audio",
            "audio": encoded_audio,
            "sample_rate": sample_rate,
            "format": "wav"
        }

    yield {
        "type": "done",
        "cancelled": cancel_event.is_set(),
        "latency": round(
            perf_counter() - start,
            2
        )
    }
