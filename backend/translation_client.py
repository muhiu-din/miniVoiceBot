import subprocess
import json
import atexit
import os

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

PYTHON_PATH = (
    BASE_DIR
    / ".venv_translation"
    / "Scripts"
    / "python.exe"
)

TRANSLATOR_PATH = (
    BASE_DIR / "backend" / "translator.py"
)

process = None

# Translation is an optional feature. Native English generation should not
# require the separate IndicTrans2 environment to be installed or healthy.
TRANSLATOR_ENABLED = os.getenv(
    "MINIVOICEBOT_RESPONSE_MODE",
    "native"
).strip().lower() == "translated"


def translator_enabled():
    return TRANSLATOR_ENABLED


def start_translator():

    global process

    if not TRANSLATOR_ENABLED:
        return

    if process is not None and process.poll() is None:
        return

    if not PYTHON_PATH.is_file():
        raise RuntimeError(f"Translator Python not found: {PYTHON_PATH}")

    missing = subprocess.run(
        [str(PYTHON_PATH), "-c",
         "import importlib.util; print(', '.join(name for name in "
         "('torch', 'transformers', 'IndicTransToolkit', 'sentencepiece') "
         "if importlib.util.find_spec(name) is None))"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout.strip()
    if missing:
        raise RuntimeError(
            f"Translator environment is missing: {missing}. "
            "From the project root, install them with "
            f"& \"{PYTHON_PATH}\" -m pip install -r requirements-translator.txt"
        )

    process = subprocess.Popen(
        [
            str(PYTHON_PATH),
            "-X", "utf8",
            "-u",
            str(TRANSLATOR_PATH),
            "--worker"
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        bufsize=1
    )

    while True:

        line = process.stdout.readline()

        if not line:
            raise RuntimeError("Translator failed to start.")

        if line.strip() == "READY":
            break

    print("Urdu translator ready!")


def translate(text):

    if not TRANSLATOR_ENABLED:
        return text

    start_translator()

    process.stdin.write(
        json.dumps(
            {"text": text},
            ensure_ascii=False
        ) + "\n"
    )

    process.stdin.flush()

    line = process.stdout.readline()

    if not line:
        raise RuntimeError("Translator stopped unexpectedly.")

    response = json.loads(line)

    if "error" in response:
        raise RuntimeError(response["error"])

    return response["text"]


def stop_translator():

    if process is not None and process.poll() is None:
        process.terminate()


atexit.register(stop_translator)
