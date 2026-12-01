# Architecture

## Layers

- **React UI (`frontend/src/`)** owns navigation, interview controls, audio
  capture, transcript review, and visual analytics. Axios calls the versioned API.
- **FastAPI routes (`backend/app/api/v1/`)** validate requests, inject the
  SQLAlchemy session and authenticated user, and delegate business logic.
- **Dependencies and core (`backend/app/api/deps.py`,
  `backend/app/core/`)** provide database sessions, JWT verification, settings,
  rate limits, and consistent safe error responses.
- **Services (`backend/app/services/`)** implement the interview lifecycle,
  persistence, analytics, LLM prompts/calls, reports, and transcription.
- **Schemas (`backend/app/schemas/`)** validate API input/output and each
  structured LLM response. ORM models (`backend/app/models/`) describe storage.
- **PostgreSQL** stores accounts, sessions, questions, answers, evaluations,
  role catalog entries, and aggregate topic statistics. Alembic manages schema
  changes; Compose seeds the role catalog after migrations.
- **External processing** uses Gemini only through `llm_service.py`. Audio is
  normalized with ffmpeg/ffprobe, then sent to the configured Whisper provider.

## Data model

`InterviewSession.role` stores the selected role's display name; it is not a
foreign key to `roles`. Role IDs are accepted as input and resolved to names
when a session is created.

```mermaid
erDiagram
    USERS ||--o{ INTERVIEW_SESSIONS : owns
    USERS ||--o{ ANSWERS : submits
    USERS ||--o{ TOPIC_STATS : tracks
    INTERVIEW_SESSIONS ||--o{ QUESTIONS : contains
    INTERVIEW_SESSIONS ||--o{ ANSWERS : groups
    QUESTIONS ||--o{ QUESTIONS : followups
    QUESTIONS ||--o| ANSWERS : answered_by
    ANSWERS ||--o| EVALUATIONS : evaluated_by

    USERS {
        int id PK
        string email UK
        string full_name
        string hashed_password
    }
    INTERVIEW_SESSIONS {
        int id PK
        int user_id FK
        string role
        string level
        json topics
        int total_questions
        string status
        int overall_score
        json report_data
    }
    QUESTIONS {
        int id PK
        int session_id FK
        int parent_question_id FK
        string text
        string topic
        int order_index
        json expected_key_points
    }
    ANSWERS {
        int id PK
        int question_id FK,UK
        int session_id FK
        int user_id FK
        text text
        string input_type
        string audio_path
    }
    EVALUATIONS {
        int id PK
        int answer_id FK,UK
        float correctness
        float relevance
        float depth
        float clarity
        float overall_score
        string prompt_version
    }
    TOPIC_STATS {
        int id PK
        int user_id FK
        string role
        string topic
        int attempts
        float average_score
    }
    ROLES {
        string id PK
        string name UK
        json topics
    }
```

Ownership is applied at the service query boundary. Session lookup requires
both `InterviewSession.id` and `InterviewSession.user_id`; answer and analytics
queries also constrain by the current user's ID. A foreign session is reported
as not found rather than revealing that it exists.

## Interview flow

1. A candidate signs up or logs in and receives a signed bearer token.
2. The browser loads public roles, then submits role, level, topics, and
   question count. The API validates the topic selection and creates a
   user-owned session.
3. Starting a session calls the question-generation service. Gemini JSON is
   parsed and validated against `QuestionGenerationOutput`; count, uniqueness,
   topic membership, and balance are checked before questions are saved.
4. The client fetches the next question. The API returns one at a time and
   omits the private expected key points.
5. Text answers go directly to the answer endpoint. Voice answers are uploaded
   for size/duration validation, converted to normalized WAV, transcribed, then
   shown to the user for review. The reviewed transcript is submitted through
   the same answer endpoint.
6. The answer service checks session ownership and state, evaluates the answer,
   persists a validated rubric, updates the user's topic statistics, and
   optionally inserts a bounded follow-up question.
7. Ending the session records completion. The report endpoint generates and
   caches a schema-validated report; score trend and skills are derived from
   saved evaluations, while weak topics use the stored per-user aggregates.

## Design decisions

- **Thin routes:** transport concerns stay in FastAPI endpoints; service modules
  own business rules and SQLAlchemy query composition.
- **Strict structured AI:** all model JSON is validated by Pydantic. The answer
  evaluator computes the weighted score in application code rather than
  trusting an LLM-supplied total.
- **User isolation:** session identifiers are not treated as authorization.
  Reads, writes, report generation, and analytics are filtered by user ID.
- **Private rubric data:** expected key points remain server-side and are
  excluded from question API responses.
- **Bounded work:** rate limits cover authentication, answer submission, and
  transcription. Audio bytes and duration are capped; LLM retries and follow-up
  counts are also bounded.
- **Consistent errors:** expected errors use `{ "error": { "code", "message" } }`.
  Validation responses avoid echoing submitted values, and unexpected errors
  return a generic message while details remain in server logs.
- **Testability:** tests use an in-memory SQLite database and deterministic
  mocked LLM outputs; no network calls or API keys are needed.
