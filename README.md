# CSRvoiceBot

CSRvoiceBot is a customer support application for text and live voice. Customers can track orders, ask about published policies and confirm support tickets. Owners manage company data, review transcripts and investigate quality flags.

![CSRvoiceBot owner dashboard with test records](docs/screenshots/overview.png)

[Open CSRvoiceBot](http://localhost:3000) or read the [technical report](CSR_REPORT.md) and [screenshot guide](docs/INTERFACE.md).

## Access and onboarding

Choose Create account and verify your identity with Clerk. At first sign-in select Customer account or Company account. Existing accounts keep their roles. Use separate sign-ins for the two roles.

- Company accounts enter a first company name. Add company in the top bar creates another private workspace. Select a company, publish policies in Knowledge and use Company settings to connect customers. Each owner can connect one company at a time. Other owners keep their own connections.
- Customers select a connected business. When multiple businesses are available, use the company selector to switch. Each company has separate customer codes, conversations and records. Owners can assign orders using the customer code in chat. Confirmed tickets link automatically.

## Try a support conversation

Fresh installs start with an empty database. For a local demo, create one company account, connect its first company and use one customer account to select it. Stop the API and run `python -m checks.seed_demo` from `backend/` with the Python environment active. The script expects exactly one owner and one customer identity. It adds Harbor Electronics (Demo), six indexed policies, orders 1001 through 1005 and tickets TKT-2001 through TKT-2003. Restart the API and connect the demo in Company settings when ready. This switches the live company for that owner.

| Try saying | Expected behaviour |
| --- | --- |
| What is the return policy? | Uses the connected company's published evidence. |
| Check my order status 1005 | Looks up the signed-in customer's order. |
| I didn't receive the payment | Offers a payment trace ticket using the previous order. |
| Create a ticket for a broken speaker | Shows a draft. Correct it, confirm it or cancel it. |
| Can you check my ticket status? | Retrieves the current ticket or lists recent tickets. |

Confirmed tickets are internal records. The agent cannot issue payments or authorize policy exceptions. Automated QA highlights possible workflow failures for human review. The local API supports one active voice connection at a time.

## Architecture

- Next.js and Clerk provide the web interface and authentication.
- FastAPI serves HTTP and WebSocket requests. LangChain tools run scoped lookups and confirmed ticket writes.
- Qwen3-4B-Instruct-2507 runs locally. BM25 and multilingual E5 retrieve policy evidence from SQLite and Chroma.
- Silero VAD detects speech in the browser. Faster Whisper transcribes audio and local MMS voices synthesize replies.

## Repository layout

```text
backend/                  FastAPI service, CSR tools, voice and retrieval
  api.py                  Web app entry point
  csr.py                  Service desk workflows and persistence
  main.py                 Optional desktop voice assistant
  desktop/                Local microphone and interruption handling
  tests/                  Automated regression tests
  checks/                 Standalone data, model and hardware checks
  experiments/            Learning scripts, archived hints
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

The response mode defaults to `native`. To use the separate IndicTrans2 translation worker, set `MINIVOICEBOT_RESPONSE_MODE=translated` and complete the translator environment setup below. The default transcription configuration in `backend/transcriber.py` requires CUDA. Install compatible NVIDIA drivers and CUDA libraries before starting the API. The first run downloads model files unless they are already cached.

### 3. Configure the frontend

Create `frontend/.env.local`:

```dotenv
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=your-clerk-publishable-key
CLERK_SECRET_KEY=your-clerk-secret-key
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001
NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8001/ws
```

Use the Clerk keys from the same Clerk application configured for the backend. Set the WebSocket URL to the backend's authenticated voice endpoint and the API URL to the backend origin. Never commit real secrets.

Install frontend packages and start the development server:

```powershell
cd frontend
npm.cmd ci --legacy-peer-deps
npm.cmd run dev -- --hostname localhost
```

Open [http://localhost:3000](http://localhost:3000).

### 4. Start the backend

In a second terminal from the repository root, activate the main environment and run:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m uvicorn api:app --host 127.0.0.1 --port 8001
```

The first startup can take time while models are downloaded and initialized. The API health endpoint is available at [http://127.0.0.1:8001/health](http://127.0.0.1:8001/health). The frontend's CORS allowlist is currently configured in `backend/api.py`; update it there if using a different frontend origin.

### 5. Optional: set up translated response mode

The browser CSR workflow uses native generation. The optional desktop assistant also supports a translation subprocess. For translated mode, create its separate environment from the project root:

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

Run the frontend checks below. Stop the backend before running separate GPU tests. The browser suite requires Chrome and the development server at http://localhost:3000. It uses temporary data and simulated sign-in.

```powershell
cd frontend
npm run lint
npm run build
node tests/visual.mjs
```

From `backend/` with the main environment active, run `python -m unittest discover -s tests` for automated coverage. This suite uses temporary databases and simulated model calls.

Run individual checks from the same directory with `python -m checks.check_database`, `python -m checks.check_rag_context` or `python -m checks.check_vector_store`. Use `python -m checks.voice_tickets` for the speech and ticket flow or `python -m checks.smoke_desk` for the full local inference check with the GPU free. Microphone and playback checks require audio hardware. The experiments folder is independent of the running service.

## Troubleshooting

- **Missing Clerk configuration:** verify `backend/.env` and `frontend/.env.local` and confirm that frontend and backend refer to the same Clerk application.
- **WebSocket connection fails:** confirm the backend is running, `NEXT_PUBLIC_WS_URL` points to its `/ws` endpoint, and the frontend origin is in `CLERK_AUTHORIZED_PARTIES`.
- **Audio device errors:** check the operating system's microphone permissions and the device selected by `sounddevice`.
- **Model download or out-of-memory errors:** allow downloads to complete, verify disk space, and free GPU memory before restarting.
- **Translator not found:** ensure `.venv_translation` exists at the repository root and includes the packages from `requirements-translator.txt`.

## License

No license file is currently included. Contact the repository owner before redistributing this project.
