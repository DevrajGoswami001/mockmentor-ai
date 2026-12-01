# MockMentor AI

MockMentor AI is an AI-assisted mock interview platform. Candidates choose a
role, level, topics, and question count; answer questions by text or voice; and
receive rubric-based feedback, bounded follow-up questions, a final report, and
longitudinal analytics. Voice answers are transcribed first and can be reviewed
before submission.

## Features

- Role- and topic-specific question generation
- Text and voice answer workflows, including editable transcripts
- Structured evaluation across correctness, relevance, depth, and clarity
- Adaptive follow-ups with per-question and per-session limits
- Seven-day practice plan and report for completed interviews
- Per-user skill analytics, score trends, and weak-topic tracking
- JWT authentication and user-scoped interview data
- Pydantic-validated LLM outputs, API error envelopes, upload size limits, and
  route-level rate limits

## Architecture

```mermaid
flowchart LR
    Browser[React + Vite] -->|JSON / multipart| API[FastAPI v1]
    API --> Auth[JWT auth and user-scoped routes]
    API --> Services[Interview and analytics services]
    Services --> DB[(PostgreSQL)]
    Services --> LLM[Gemini via llm_service]
    Services --> Speech[Whisper transcription]
    API -->|validated JSON| Browser
```

For layers, relationships, and the complete session flow, see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

- Backend: Python 3.11, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2
- Database: PostgreSQL (SQLite is used for isolated tests)
- AI: Gemini for questions, evaluation, follow-up decisions, and reports;
  OpenAI Whisper API or local faster-whisper for transcription
- Frontend: React 18, Vite, Axios, Recharts
- Runtime: Docker Compose, nginx, ffmpeg/ffprobe

## Setup

### Docker Compose (recommended)

Docker Compose starts PostgreSQL, applies Alembic migrations, seeds the role
catalog, starts the API, and serves the production frontend:

```sh
docker compose up --build
```

Open the UI at `http://localhost:5173`, the API at
`http://localhost:8000/api/v1`, and the OpenAPI page at
`http://localhost:8000/docs`. Compose defaults are for local development only.
Set `SECRET_KEY`, `POSTGRES_PASSWORD`, and any API keys in the shell or a
root-level Compose `.env` file before using non-local environments. In
`ENV=prod`, `SECRET_KEY` must be at least 32 characters. Use a URL-safe
PostgreSQL password because it is included in `DATABASE_URL`.

The Gemini key is only needed for question generation, answer evaluation,
follow-up decisions, and report generation. Set `OPENAI_API_KEY` only when
using `WHISPER_PROVIDER=api`; local Whisper uses faster-whisper from the backend
requirements and downloads its configured model when needed. All tests run
without either key.

### Local development

On Windows, after the one-time setup below, start the backend and frontend
together from the repository root:

```powershell
py backend\main.py
```

The runner reuses an existing MockMentor backend when available, otherwise
starts one on an available port between `8001` and `8099`. It starts the
frontend on `5174` or `5173`, points it at that backend, and stops only the
processes it started when you press Ctrl+C.

1. Install Python 3.11, Node.js 20, PostgreSQL, and ffmpeg/ffprobe.
2. Create a database and configure `backend/.env` using
   [backend/.env.example](backend/.env.example). Do not commit credentials.
3. Install and start the backend from `backend/`:

   ```sh
   python -m venv .venv
   # Activate the virtual environment, then:
   pip install -r requirements.txt
   alembic upgrade head
   python scripts/seed_roles.py
   uvicorn app.main:app --reload
   ```

4. Configure `frontend/.env` using [frontend/.env.example](frontend/.env.example),
   then start the UI from `frontend/`:

   ```sh
   npm ci
   npm run dev
   ```

The local Vite server runs at `http://localhost:5173`. The default API URL is
`http://localhost:8000/api/v1`.

### Tests

From `backend/`, run:

```sh
python -m pytest
```

The test fixtures override the database with an in-memory SQLite database and
mock Gemini responses. No external API key or service is required.

## Environment variables

Backend settings are defined in `backend/app/core/config.py`; Compose variables
are listed below. Secrets should be provided through the environment and never
committed.

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy connection string | PostgreSQL on localhost |
| `SECRET_KEY` | JWT signing secret | Development placeholder; production requires at least 32 characters |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime | `30` |
| `GEMINI_API_KEY` | Gemini API credential | empty |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.6-flash` |
| `GEMINI_MAX_RETRIES` | Additional transient-failure retries | `3` |
| `GEMINI_RETRY_BACKOFF_SECONDS` | Initial retry delay | `0.5` |
| `OPENAI_API_KEY` | OpenAI Whisper credential | empty |
| `WHISPER_PROVIDER` | `api` or `local` transcription | `local` |
| `MAX_AUDIO_SIZE_MB` | Maximum audio file size | `25` |
| `MAX_AUDIO_DURATION_SECONDS` | Maximum accepted recording length | `300` |
| `MAX_UPLOAD_REQUEST_OVERHEAD_MB` | Multipart allowance above the audio cap | `1` |
| `AUDIO_DIR` | Temporary persisted audio directory | `data/audio` |
| `FFMPEG_TIMEOUT_SECONDS` | Audio conversion timeout | `60` |
| `AUTH_RATE_LIMIT`, `TRANSCRIBE_RATE_LIMIT`, `ANSWER_RATE_LIMIT` | Per-IP route limits | `5/minute`, `10/minute`, `20/minute` |
| `MAX_FOLLOWUPS_PER_QUESTION` | Follow-up cap for one original question | `1` |
| `MAX_FOLLOWUPS_PER_SESSION` | Follow-up cap for one interview | `3` |
| `CORS_ORIGINS` | JSON array of allowed browser origins | Local Vite origins |
| `APP_NAME`, `APP_VERSION`, `ENV` | API metadata and runtime mode | Project defaults |

Compose accepts `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`,
`POSTGRES_PORT`, `BACKEND_PORT`, `FRONTEND_PORT`, `VITE_API_URL`, and backend
settings listed above (including token lifetime, Gemini retries, follow-up
caps, CORS origins, and rate limits). `VITE_API_URL` is embedded during the
frontend image build. Compose constructs `DATABASE_URL` from the PostgreSQL
variables.

## Screenshots

Add UI captures under [docs/screenshots/](docs/screenshots/). The directory is
currently an empty placeholder; no screenshots are included yet.

## API overview

All endpoints are under `/api/v1`. Authentication uses
`Authorization: Bearer <access_token>`. Main groups:

- `/auth`: signup, login, and current-user lookup
- `/roles`: public role catalog
- `/interviews`: session lifecycle, question retrieval, and answer submission
- `/transcribe`: authenticated audio transcription
- `/reports`: final session report
- `/analytics`: authenticated overview, score trend, weak topics, and skill scores
- `/health`: liveness endpoint

For request/response shapes, authentication rules, and error formats, see
[docs/API.md](docs/API.md).
