<p align="center">
  <img src="frontend/public/logo.png" width="96" alt="Sign Language Detection logo" />
</p>

<h1 align="center">Sign Language Detection</h1>

<p align="center">
  <strong>Real-time ASL fingerspelling in the browser, powered by MediaPipe and ONNX.</strong>
</p>

<p align="center">
  <a href="https://github.com/Smiky0/Sign-Language-Detection/actions/workflows/docker-image.yml">
    <img src="https://github.com/Smiky0/Sign-Language-Detection/actions/workflows/docker-image.yml/badge.svg" alt="CI" />
  </a>
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white" alt="TypeScript 5.7" />
  <img src="https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11" />
  <img src="https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white" alt="Docker" />
</p>

---

Point a webcam at your hand. The browser streams frames over a persistent WebSocket to a FastAPI inference service, which classifies 24 static ASL letters and assembles them into text. An optional Gemini pass turns the raw fingerspelling into readable sentences.

### At a glance

| Area | Implementation |
| --- | --- |
| **Frontend** | React 19, TypeScript, Vite 6, Tailwind CSS 4 |
| **Streaming** | Binary WebSocket, 10 FPS, WebP, max 640×480, one in-flight frame, 1 MB backpressure cap |
| **Inference** | MediaPipe Hands → 42 normalized features → ONNX Runtime → 20-frame majority vote |
| **Models** | Residual MLP ensemble (default) or Random Forest baseline, switched with `MODEL_KIND` |
| **Reliability** | Auto-reconnect with jitter, stale-socket guards, newest-frame queue, per-frame error isolation |
| **Delivery** | Multi-stage Docker builds, Docker Compose, health checks, GitHub Actions CI |

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser · React + TypeScript"]
        Cam[Webcam 640x480] --> Sender[Frame sender<br/>1 in-flight · 1 MB cap]
        UI[Transcript + Gemini autocorrect]
    end

    subgraph Backend["FastAPI · Python 3.11"]
        WS["WS /predict"] --> Reader[Receiver task]
        Reader --> Queue[(Latest-frame queue<br/>maxsize = 1)]
        Queue --> Worker[Inference worker thread]
        Worker --> MP[MediaPipe Hands]
        MP --> ONNX[ONNX Runtime]
        ONNX --> Vote[20-frame vote]
        Vote --> WS
    end

    Sender -->|"binary WebP @ 10 FPS"| WS
    WS -->|"letter / space"| UI
```

The service also exposes `GET /health` for container and uptime checks.

## How it works

1. The user grants webcam access and the frontend captures a frame every 100 ms.
2. Frames are scaled to at most 640×480 and encoded as binary WebP. Capture is skipped when the socket is not open, the send buffer exceeds 1 MB, or a frame is already in flight.
3. The backend immediately replaces any unprocessed frame with the newest one, so slow inference never builds an unbounded backlog.
4. A worker thread extracts 21 hand landmarks, crops the hand to a padded 400×400 square, and re-extracts normalized landmarks into a 42-value feature vector.
5. ONNX Runtime classifies the vector. A 20-frame majority vote (minimum 40% share) stabilizes the output; a single space is emitted when the hand leaves the frame.
6. Letters accumulate in the transcript. Gemini autocorrect is optional and can be aborted or timed out without blocking recognition.

## Engineering highlights

The model is only half the problem. The interesting work is keeping a real-time stream responsive when inference is slower than capture.

| Challenge | Implementation | Outcome |
| --- | --- | --- |
| Socket churn from changing React callbacks | Prediction handlers are held in refs; the socket effect depends only on stable inputs | A new prediction no longer tears down the connection |
| Producer faster than consumer | One in-flight frame on the client; server keeps only the newest queued frame | Latency stays bounded instead of growing with a backlog |
| CPU inference blocking the event loop | `asyncio.to_thread` with a semaphore (2 concurrent calls) | Health checks and WebSocket pings stay responsive |
| Repeated model initialization | ONNX session loaded once; MediaPipe lifecycle owned per connection | No model setup in the hot path |
| Corrupt or incomplete input | `imdecode` null check, 21-landmark validation, per-frame exception boundary | One bad frame cannot kill the session |
| Flaky networks and half-open sockets | Exponential backoff (500 ms → 8 s, jitter), epoch guards, tab-visibility pause | Automatic recovery without duplicate sockets |
| No-hand noise in the transcript | Vote window plus space emitted only after the hand exits (60% no-hand threshold) | No space spam while the hand is absent |

## Model pipeline

- **24 static classes:** A–Y, excluding the motion-based letters **J** and **Z**.
- **Features:** 21 MediaPipe landmarks × (x, y), normalized by the 400 px crop, for 42 inputs per sample.
- **Ensemble head:** dense residual MLP (512 → 256 → 128 → 64) with batch normalization, LeakyReLU, and dropout, exported to ONNX with `tf2onnx`.
- **Random Forest head:** 100-tree scikit-learn baseline exported with `skl2onnx`.
- **Runtime switch:** `MODEL_KIND=ensemble` (default) or `MODEL_KIND=random_forest`; `MODEL_PATH` overrides the artifact.

Training and data-collection scripts live in [`backend/scripts/`](backend/scripts). The exported models and landmark datasets are included in [`backend/models/`](backend/models) and [`backend/data/`](backend/data) for reproducibility.

## Project structure

```text
.
├── frontend/
│   ├── src/
│   │   ├── components/      # WebcamFeed, controls, navbar
│   │   ├── pages/           # Transcript, autocorrect, UI state
│   │   └── main.tsx
│   ├── public/
│   ├── Dockerfile
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI + WebSocket entry point
│   │   ├── config.py        # Environment-driven settings
│   │   ├── predictor.py     # MediaPipe + ONNX pipeline
│   │   └── vision/          # Landmark extraction and crop helpers
│   ├── scripts/
│   │   ├── capture/         # Dataset collection
│   │   ├── data/            # Dataset assembly
│   │   ├── demos/           # Standalone webcam demos
│   │   └── train/           # Random Forest and ensemble training
│   ├── data/                # Landmark CSVs
│   ├── models/              # Exported ONNX artifacts
│   ├── requirements/        # server.txt and training.txt
│   └── Dockerfile
├── docker-compose.yml       # Frontend + backend stack
└── .github/workflows/       # CI image builds
```

## Quick start

### Prerequisites

- Node.js 20+
- Python 3.11
- [uv](https://docs.astral.sh/uv/) (recommended) or `pip`
- A webcam
- Optional: a Gemini API key for sentence autocorrect

### Backend

```bash
cd backend
uv venv --python 3.11
uv pip install -r requirements/server.txt
uv run python -m app.main
```

The server starts on `http://0.0.0.0:8010`.

```bash
curl http://localhost:8010/health
# {"status":"ok","model":"ensemble","connections":0}
```

Use the Random Forest baseline instead:

```bash
MODEL_KIND=random_forest uv run python -m app.main
```

On PowerShell: `$env:MODEL_KIND="random_forest"; uv run python -m app.main`.

### Frontend

```bash
cd frontend
npm ci
cp .env.example .env      # Windows: Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. If `VITE_BACKEND_WS_URL` is unset, the frontend uses the same-origin `/predict` path, which the Vite dev server proxies to the backend. Set `VITE_BACKEND_HTTP_URL` to change the proxy target.

Autocorrect is disabled when `VITE_GEMINI_API_KEY` or `VITE_GEMINI_PROMPT` is missing; recognition still works.

### Docker

From the repository root:

```bash
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8010`

The compose build passes `VITE_BACKEND_WS_URL=ws://localhost:8010/predict`. Vite variables are baked in at build time, so for a hosted deployment rebuild with your public `wss://` URL and terminate TLS at a reverse proxy. To enable autocorrect in Docker, export `VITE_GEMINI_API_KEY` and `VITE_GEMINI_PROMPT` before running compose.

### Dataset collection and training

Training dependencies are separate from the server image:

```bash
cd backend
uv pip install -r requirements/training.txt
```

Collect samples interactively, merge the per-class CSVs, then retrain either head:

```bash
uv run python -m scripts.capture.collect_from_camera A
uv run python -m scripts.capture.collect_from_images
uv run python -m scripts.data.merge_dataset
uv run python -m scripts.train.train_random_forest
uv run python -m scripts.train.train_ensemble
```

`collect_from_camera` writes to `backend/data/raw/`; `collect_from_images` converts labeled images from `backend/data/images/`. Generated models are written to `backend/models/`.

## API

| Endpoint | Protocol | Contract |
| --- | --- | --- |
| `GET /health` | HTTP | Returns status, active model, and connection count |
| `WS /predict` | WebSocket | Client sends binary image frames; server returns one letter (A–Y, no J/Z) or a single space |

## Configuration

### Backend

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | Bind address |
| `PORT` | `8010` | Server port |
| `MODEL_KIND` | `ensemble` | `ensemble` or `random_forest` |
| `MODEL_PATH` | auto | Explicit path to an `.onnx` model |
| `FRAME_WINDOW` | `20` | Frames per prediction vote |
| `MIN_VOTE_FRACTION` | `0.4` | Minimum share for a winning letter |
| `MAX_CONCURRENT_INFERENCE` | `2` | Parallel inference calls |
| `MAX_CONNECTIONS` | `8` | Concurrent WebSocket clients |
| `ALLOWED_ORIGINS` | `*` | Comma-separated WebSocket origin allowlist |
| `LOG_LEVEL` | `INFO` | Python log level |

### Frontend

| Variable | Purpose |
| --- | --- |
| `VITE_BACKEND_WS_URL` | WebSocket URL, e.g. `ws://localhost:8010/predict` |
| `VITE_BACKEND_HTTP_URL` | Dev proxy target, default `http://127.0.0.1:8010` |
| `VITE_GEMINI_API_KEY` | Gemini key; omit to disable autocorrect |
| `VITE_GEMINI_MODEL` | Gemini model name, default `gemini-2.5-flash` |
| `VITE_GEMINI_PROMPT` | Instruction used for autocorrect |

## Quality checks

```bash
npm --prefix frontend run lint
npm --prefix frontend run build
python -m compileall backend/app backend/scripts
```

The streaming path has also been exercised end to end: a live multi-frame WebSocket stream remained connected through the Vite proxy, and the active-connection count returned to zero after disconnect. Docker image builds run in CI for both services.

## Limitations and next steps

- Static fingerspelling only; **J** and **Z** require motion, not a single frame.
- MediaPipe and ONNX run on CPU. A GPU/TFLite path or a dedicated inference queue would raise throughput.
- Gemini is called directly from the browser. A production deployment should proxy it server-side and keep the key out of the bundle.
- Rate limiting is currently connection-count based; per-user authentication and quotas are future work.
- Automated `pytest` and browser-level Playwright coverage would make regressions in the streaming protocol easier to catch.

---

Built with React, TypeScript, FastAPI, MediaPipe, ONNX Runtime, Tailwind CSS, and Docker.
