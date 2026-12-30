from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

from time import perf_counter
from pathlib import Path
from math import log
import re


MODEL_SIZE = "large-v3-turbo"

DEVICE = "cuda"

COMPUTE_TYPE = "int8_float16"

SAMPLE_RATE = 16000

# Set to "ur" to force Urdu.
# Set to "en" to force English.
# Set to None for bilingual detection.

FORCED_LANGUAGE = None
HOTWORDS_PATH = Path(__file__).with_name("whisper_hotwords.txt")

print("Loading Whisper model...")

model = WhisperModel(
    MODEL_SIZE,
    device=DEVICE,
    compute_type=COMPUTE_TYPE
)

print("Whisper model ready!")


def load_hotwords():
    """Read the single hint list and keep complete entries within the prompt budget."""
    if not HOTWORDS_PATH.exists():
        return None

    entries = [
        line.strip()
        for line in HOTWORDS_PATH.read_text(encoding="utf-8-sig").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    selected = []
    seen = set()
    limit = model.max_length // 2 - 1
    for entry in entries:
        if entry.casefold() in seen:
            continue
        candidate = ", ".join((*selected, entry))
        tokens = model.hf_tokenizer.encode(" " + candidate, add_special_tokens=False).ids
        if len(tokens) > limit:
            break
        selected.append(entry)
        seen.add(entry.casefold())
    if len(selected) < len(entries):
        print(f"Whisper hints: using {len(selected)} of {len(entries)} entries")
    return ", ".join(selected) or None


# ============================
# BILINGUAL LANGUAGE DETECTION
# ============================

def language_scores(audio):

    detected, confidence, probabilities = (
        model.detect_language(audio)
    )

    scores = dict(probabilities)

    urdu_score = scores.get("ur", 0.0)

    hindi_score = scores.get("hi", 0.0)

    english_score = scores.get("en", 0.0)


    # Spoken Hindi and Urdu have substantial
    # similarities. Treat Hindi detection as
    # a possible Urdu speech signal.

    urdu_combined = urdu_score + hindi_score


    print("\nLanguage detection:")

    print("Original detection:", detected)

    print("Original confidence:", round(confidence, 4))

    print("Urdu:", round(urdu_score, 4))

    print("Hindi:", round(hindi_score, 4))

    print("English:", round(english_score, 4))


    if english_score > urdu_combined:

        selected = "en"

    else:

        selected = "ur"


    print("Detected language:", selected)

    return selected, {"en": english_score, "ur": urdu_combined}


def detect_language(audio):
    return language_scores(audio)[0]


# ============================
# SPEECH TRANSCRIPTION
# ============================

def transcribe_candidate(audio, language, use_hotwords=False):
    segments, _ = model.transcribe(
        audio,
        task="transcribe",
        language=language,
        hotwords=load_hotwords() if use_hotwords and language == "en" else None,
        beam_size=5,
        temperature=0.0,
        vad_filter=False,
        condition_on_previous_text=False,
        no_speech_threshold=0.6,
        log_prob_threshold=-1.0,
        compression_ratio_threshold=2.4,
    )
    segments = [
        segment for segment in segments
        if segment.compression_ratio <= 2.4
        and not (segment.no_speech_prob > 0.8 and segment.avg_logprob < -0.5)
    ]
    text = " ".join(segment.text.strip() for segment in segments).strip()
    if re.search(r"([^\W\d_])\1{7,}", text):
        return "", []
    return text, segments


def candidate_score(text, segments, language, probabilities):
    if not text or not segments:
        return float("-inf")

    weights = [max(1, len(segment.tokens)) for segment in segments]
    score = sum(
        segment.avg_logprob * weight
        for segment, weight in zip(segments, weights)
    ) / sum(weights)

    words = re.findall(r"[^\W_]+", text.casefold())
    if len(words) > 1:
        # A short repeated word is a common forced-language hallucination.
        score -= 0.55 * (1 - len(set(words)) / len(words)) * 2

    other = "ur" if language == "en" else "en"
    prior = 0.12 * log(
        (probabilities.get(language, 0) + 0.05)
        / (probabilities.get(other, 0) + 0.05)
    )
    return score + max(-0.2, min(0.2, prior))


def transcribe_audio(audio_path, preferred_language=None):

    start = perf_counter()


    audio = decode_audio(
        str(audio_path),
        sampling_rate=SAMPLE_RATE
    )


    if len(audio) == 0 or abs(audio).max() < 0.001:

        return "", "ur"


    if preferred_language in ("ur", "en"):
        language = preferred_language
        text, segments = transcribe_candidate(audio, language, use_hotwords=True)
    elif FORCED_LANGUAGE in ("ur", "en"):
        language = FORCED_LANGUAGE
        text, segments = transcribe_candidate(audio, language, use_hotwords=True)
    elif preferred_language == "auto":
        language = detect_language(audio)
        text, segments = transcribe_candidate(audio, language, use_hotwords=True)
    else:
        detected, probabilities = language_scores(audio)
        candidates = {
            language: transcribe_candidate(audio, language, use_hotwords=True)
            for language in ("ur", "en")
        }
        scores = {
            language: candidate_score(*candidates[language], language, probabilities)
            for language in candidates
        }
        language = max(
            ("ur", "en"),
            key=lambda candidate: (scores[candidate], candidate == detected),
        )
        text, segments = candidates[language]
        print("Bilingual candidates:", {
            key: {"text": value[0], "score": round(scores[key], 3)}
            for key, value in candidates.items()
        })

    print("\n========== TRANSCRIPTION ==========")

    print("Audio duration:", round(
        len(audio) / SAMPLE_RATE, 2
    ))

    print("Selected language:", language)

    print("Transcription:", text)


    for index, segment in enumerate(
        segments,
        start=1
    ):

        print(

            f"Segment {index}: "

            f"Log probability="
            f"{segment.avg_logprob:.3f}, "

            f"No speech="
            f"{segment.no_speech_prob:.3f}"
        )


    print(

        f"Whisper latency: "

        f"{perf_counter() - start:.2f}s"
    )

    print("===================================\n")


    return text, language
