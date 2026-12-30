import io
import tempfile
import base64

from pathlib import Path
from scipy.io.wavfile import write
from time import perf_counter

from transcriber import transcribe_audio
from conversation import stream_chat
from speaker import synthesize
from speech_text import speech_parts
from translation_client import translator_enabled


def process_audio(
    audio_bytes,
    cancel_event,
    tenant_id=None,
    preferred_language=None, company=None, call=None, customer=None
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

    if company is not None:
        from csr import respond
        if len(user_text.strip()) > 500:
            yield {"type": "error", "message": "Please use a shorter question."}
            return
        result = respond(company, tenant_id, call.get("id"), user_text.strip(), "voice", cancel_event, customer)
        if result is None:
            return
        call["id"] = result["call_id"]
        sentences = [result["answer"]]
    else:
        sentences = stream_chat(user_text, language, cancel_event, tenant_id=tenant_id)

    for sentence in sentences:

        if cancel_event.is_set():
            break

        if company:
            speech_language = "ur" if any("\u0600" <= c <= "\u06ff" for c in sentence) else "en"
        else:
            speech_language = language if translator_enabled() else "en"

        yield {
            "type": "text",
            "text": sentence,
            "pending": result.get("pending") if company else None,
            "language": speech_language
        }

        parts = speech_parts(sentence) if company else [(sentence, speech_language)]
        for part, voice in parts:
            if cancel_event.is_set():
                return
            try:
                audio, sample_rate = synthesize(part, voice)
                if audio is None:
                    raise ValueError("empty speech")
            except Exception:
                yield {"type": "audio_unavailable", "message": "Audio unavailable. Read the reply in your transcript."}
                break
            if cancel_event.is_set():
                return
            buffer = io.BytesIO()
            write(buffer, sample_rate, audio)
            yield {"type": "audio", "audio": base64.b64encode(buffer.getvalue()).decode("ascii"),
                   "sample_rate": sample_rate, "format": "wav"}

    yield {
        "type": "done",
        "cancelled": cancel_event.is_set(),
        "latency": round(
            perf_counter() - start,
            2
        )
    }
