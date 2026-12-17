# MiniVoiceBot

MiniVoiceBot is a bilingual voice assistant with a browser interface and a local Python backend. It accepts live microphone audio, transcribes speech, generates a response with a local language model, and returns spoken audio. The knowledge area lets signed-in users add documents and retrieve relevant information in conversations using tenant-scoped vector search.

## Features

- Live browser voice conversations over an authenticated WebSocket.
- Speech recognition with Faster-Whisper and voice activity detection.
- Local text generation and Urdu/English speech synthesis using Hugging Face models.
- Urdu translation through the separate IndicTrans2 worker environment (translated response mode).
- Document ingestion, chunking, fact extraction, and hybrid keyword/vector retrieval.
- Per-user knowledge collections and SQLite-backed document metadata.
- Next.js frontend with Clerk authentication.

Models are downloaded from Hugging Face the first time they are needed unless local model paths are configured. Model weights are large; plan for substantial disk space and RAM. A compatible NVIDIA GPU can improve model performance, while CPU-only operation may be slow. `bitsandbytes` GPU support varies by operating system and CUDA version.

## Repository layout

```text
backend/                  FastAPI API, voice pipeline, retrieval, and model code
frontend/                 Next.js web application
audio/                    Runtime audio files
data/                     Runtime SQLite and Chroma data (ignored by Git)
requirements.txt           Main Python environment dependencies
requirements-translator.txt  Separate IndicTrans2 worker dependencies
```

## Prerequisites

- Python 3.11 is recommended for the audio and model dependencies.
- Node.js 20 or newer and npm.
- A working microphone and audio input device for live voice use.
- Hugging Face access and storage for the language, embedding, transcription, and speech models.
- A Clerk application for authentication.

The current translator launcher uses `.venv_translation/Scripts/python.exe`, so its separate worker setup is Windows-specific. The backend also uses `sounddevice`, which may require system audio libraries and a microphone device.

## Setup

Run commands from the repository root unless noted otherwise.

### 1. Create the main Python environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Install a PyTorch build compatible with your hardware and CUDA version if the default `torch` installation is not suitable. Check the official PyTorch install selector before choosing a CUDA-specific command.

### 2. Configure the backend

Create `backend/.env` with the Clerk backend settings:

```dotenv
CLERK_ISSUER=https://your-clerk-instance.clerk.accounts.dev
CLERK_AUTHORIZED_PARTIES=http://localhost:3000
```

`CLERK_ISSUER` must be the issuer for your Clerk instance. Add every frontend origin that should be allowed to authenticate, comma-separated, to `CLERK_AUTHORIZED_PARTIES`.

The response mode defaults to `native`. To use the separate IndicTrans2 translation worker, set `MINIVOICEBOT_RESPONSE_MODE=translated` and complete the translator environment setup below. Model configuration can be adjusted with `MINIVOICEBOT_QWEN_MODEL_PATH` and `MINIVOICEBOT_EMBEDDING_MODEL_PATH` when using complete local model snapshots. Whisper runtime settings are available through `MINIVOICEBOT_WHISPER_DEVICE` (`cpu` or `cuda`) and `MINIVOICEBOT_WHISPER_COMPUTE_TYPE`.

### 3. Configure the frontend

Create `frontend/.env.local`:

```dotenv
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=your-clerk-publishable-key
CLERK_SECRET_KEY=your-clerk-secret-key
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
```

Use the Clerk keys from the same Clerk application configured for the backend. Set the WebSocket URL to the backend's authenticated voice endpoint and the API URL to the backend origin. Never commit real secrets.

Install frontend packages and start the development server:

```powershell
cd frontend
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### 4. Start the backend

In a second terminal from the repository root, activate the main environment and run:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

The first startup can take time while models are downloaded and initialized. The API health endpoint is available at [http://localhost:8000/health](http://localhost:8000/health). The frontend's CORS allowlist is currently configured in `backend/api.py`; update it there if using a different frontend origin.

### 5. Optional: set up translated response mode

The default native bilingual response mode does not need the translation subprocess. For translated mode, create its separate environment from the project root:

```powershell
py -3.11 -m venv .venv_translation
.\.venv_translation\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-translator.txt
deactivate
```

Then set `MINIVOICEBOT_RESPONSE_MODE=translated` in the backend environment and restart the backend. The translation model is downloaded on first use.

## Data and privacy

Conversation inference, transcription, speech synthesis, and document retrieval use local model runtimes. Authentication is provided by Clerk. SQLite files, Chroma vector indexes, local environments, model weights, and generated audio are excluded from Git by `.gitignore`; back up any local data you need to keep.

## Development

Frontend linting:

```powershell
cd frontend
npm run lint
```

Backend development checks are implemented as scripts under `backend/` (for example, `test_rag_context.py` and `test_vector_store.py`). Run individual scripts from the `backend` directory with the main environment active when you want to exercise them; some checks may initialize or download models.

## Troubleshooting

- **Missing Clerk configuration:** verify `backend/.env` and `frontend/.env.local` and confirm that frontend and backend refer to the same Clerk application.
- **WebSocket connection fails:** confirm the backend is running, `NEXT_PUBLIC_WS_URL` points to its `/ws` endpoint, and the frontend origin is in `CLERK_AUTHORIZED_PARTIES`.
- **Audio device errors:** check the operating system's microphone permissions and the device selected by `sounddevice`.
- **Model download or out-of-memory errors:** allow downloads to complete, verify disk space, select CPU mode where appropriate, or configure a local model snapshot path.
- **Translator not found:** ensure `.venv_translation` exists at the repository root and includes the packages from `requirements-translator.txt`.

## License

No license file is currently included. Contact the repository owner before redistributing this project.
