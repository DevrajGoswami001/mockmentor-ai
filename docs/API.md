# API reference

Base URL: `http://localhost:8000/api/v1`. The OpenAPI UI is at
`http://localhost:8000/docs`.

Protected endpoints require `Authorization: Bearer <access_token>`. Public
endpoints are health and role catalog reads. JSON errors use
`{"error":{"code":"NOT_FOUND","message":"Interview session was not found"}}`;
request-validation details are intentionally not echoed.

Rate limits are per client IP: signup and login each allow 5 requests/minute,
transcription allows 10/minute, and answer submission allows 20/minute.
Transcription accepts a file up to `MAX_AUDIO_SIZE_MB` and
`MAX_AUDIO_DURATION_SECONDS`.

## Health

### `GET /health` — public

- **Request:** no body.
- **Response (200):**

  ```json
  {"status": "ok", "env": "dev", "version": "0.1.0"}
  ```

## Authentication

### `POST /auth/signup` — public

- **Request:**

  ```json
  {"email": "sam@example.com", "full_name": "Sam Candidate", "password": "secure-password"}
  ```

- **Response (201):**

  ```json
  {"id": 12, "email": "sam@example.com", "full_name": "Sam Candidate", "created_at": "2026-01-15T10:00:00Z"}
  ```

### `POST /auth/login` — public

- **Request:**

  ```json
  {"email": "sam@example.com", "password": "secure-password"}
  ```

- **Response (200):**

  ```json
  {"access_token": "<JWT>", "token_type": "bearer"}
  ```

### `GET /auth/me` — bearer token required

- **Request:** no body.
- **Response (200):**

  ```json
  {"id": 12, "email": "sam@example.com", "full_name": "Sam Candidate", "created_at": "2026-01-15T10:00:00Z"}
  ```

## Role catalog

### `GET /roles` — public

- **Request:** no body.
- **Response (200):**

  ```json
  [{"id": "python-backend-developer", "name": "Python Backend Developer", "topics": ["OOP", "APIs", "Databases"]}]
  ```

### `GET /roles/{role_id}` — public

- **Request:** path parameter such as `python-backend-developer`.
- **Response (200):**

  ```json
  {"id": "python-backend-developer", "name": "Python Backend Developer", "topics": ["OOP", "APIs", "Databases"]}
  ```

## Interviews

### `POST /interviews` — bearer token required

- **Request:**

  ```json
  {"role": "python-backend-developer", "level": "intermediate", "topics": ["APIs", "Databases"], "total_questions": 5}
  ```

- **Response (201):**

  ```json
  {"id": 34, "role": "Python Backend Developer", "level": "intermediate", "topics": ["APIs", "Databases"], "total_questions": 5, "status": "created", "overall_score": null, "started_at": null, "ended_at": null, "created_at": "2026-01-15T10:00:00Z"}
  ```

Role input may be the catalog ID or name. Topics must be unique and supported
by the selected role; question count is 1–20.

### `POST /interviews/{session_id}/start` — bearer token required

- **Request:** no body.
- **Response (200):** session metadata with `"status": "in_progress"`. Generated
  questions and private expected key points are not included.

  ```json
  {"id": 34, "role": "Python Backend Developer", "level": "intermediate", "topics": ["APIs", "Databases"], "total_questions": 5, "status": "in_progress", "overall_score": null, "started_at": "2026-01-15T10:01:00Z", "ended_at": null, "created_at": "2026-01-15T10:00:00Z"}
  ```

### `GET /interviews/{session_id}/next-question` — bearer token required

- **Request:** no body.
- **Response (200):** a question with private evaluation key points excluded;
  returns JSON `null` when no unpresented question remains.

  ```json
  {"id": 80, "session_id": 34, "text": "How would you design a stable API?", "topic": "APIs", "difficulty": "medium", "order_index": 0, "is_followup": false, "parent_question_id": null}
  ```

### `POST /interviews/{session_id}/end` — bearer token required

- **Request:** no body.
- **Response (200):** session metadata with `"status": "completed"` and an
  `ended_at` timestamp, using the session response shape above.

### `GET /interviews` — bearer token required

- **Request:** no body.
- **Response (200):** array of the current user's session metadata, using the
  session response shape above.

### `GET /interviews/{session_id}` — bearer token required

- **Request:** no body.
- **Response (200):** one session metadata object, using the session response
  shape above. Sessions owned by other users return 404.

## Answers and transcription

### `POST /interviews/{session_id}/questions/{question_id}/answer` — bearer token required

- **Request (text answer):**

  ```json
  {"text": "I would version the API and maintain compatibility for existing clients.", "time_taken_seconds": 42}
  ```

- **Request (reviewed voice transcript):**

  ```json
  {"text": "I would version the API and maintain compatibility for existing clients.", "time_taken_seconds": 42, "input_type": "voice", "audio_path": "12/recording.webm"}
  ```

- **Response (201):** saved answer, calculated rubric evaluation, optional
  follow-up, and progress:

  ```json
  {
    "answer": {"id": 91, "question_id": 80, "session_id": 34, "user_id": 12, "text": "I would version the API and maintain compatibility for existing clients.", "audio_path": null, "transcript": null, "input_type": "text", "time_taken_seconds": 42, "created_at": "2026-01-15T10:05:00Z"},
    "evaluation": {"id": 91, "answer_id": 91, "correctness": 7, "relevance": 8, "depth": 6, "clarity": 8, "overall_score": 7.2, "strengths": ["Addresses compatibility."], "weaknesses": [], "missing_points": [], "feedback": "Add a specific migration strategy.", "improved_answer_example": "Version endpoints and explain compatibility.", "followup_recommended": false, "prompt_version": "1.0", "created_at": "2026-01-15T10:05:00Z"},
    "followup_question": null,
    "answered_count": 1,
    "total": 5
  }
  ```

Answers can be submitted only once per question and only while a session is in
progress.

### `POST /transcribe` — bearer token required

- **Request:** `multipart/form-data` containing `session_id`, `question_id`, and
  `audio` (recording file). Example:

  ```sh
  curl -X POST http://localhost:8000/api/v1/transcribe \
    -H "Authorization: Bearer <JWT>" \
    -F "session_id=34" -F "question_id=80" \
    -F "audio=@answer.webm;type=audio/webm"
  ```

- **Response (200):**

  ```json
  {"transcript": "I would version the API.", "language": "en", "duration": 8.4, "audio_path": "12/recording.webm"}
  ```

Transcription does not submit or evaluate the answer. The user can edit the
returned transcript before calling the answer endpoint.

## Reports

### `GET /reports/{session_id}` — bearer token required

- **Request:** no body.
- **Response (200):** a cached or newly generated report with session metadata,
  score, question answers/evaluations, topic feedback, and exactly seven
  improvement-plan entries. The score is computed from stored evaluations.
  Sessions owned by another user return 404.

  ```json
  {
    "session_id": 34,
    "role": "Python Backend Developer",
    "level": "intermediate",
    "overall_score": 72,
    "summary": "A useful practice session.",
    "overall_assessment": "The candidate gave relevant answers.",
    "top_strengths": ["Explained compatibility."],
    "key_weaknesses": ["Add concrete examples."],
    "topic_wise_feedback": [{"topic": "APIs", "score": 72, "feedback": "Relevant answer.", "next_steps": ["Practice migration strategies."]}],
    "recommended_resources_or_topics": ["API versioning"],
    "7_day_improvement_plan": [{"day": 1, "focus": "API design", "activities": ["Explain one design decision aloud."]}],
    "questions": []
  }
  ```

The plan shown is abbreviated for readability; the actual response always
contains days 1 through 7 in order.

## Analytics

All analytics below are bearer-token protected and scoped to the current user.

### `GET /analytics/overview`

- **Request:** no body.
- **Response (200):**

  ```json
  {"total_sessions": 4, "total_answers": 18, "average_score": 74.2, "best_topic": null, "weakest_topic": null}
  ```

`best_topic` and `weakest_topic` are either `null` or a topic-stat object with
`topic`, `role`, `attempts`, `average_score`, `last_score`, and `updated_at`.

### `GET /analytics/trend`

- **Request:** no body.
- **Response (200):**

  ```json
  [{"session_id": 34, "role": "Python Backend Developer", "date": "2026-01-15T10:10:00Z", "score": 74.2}]
  ```

### `GET /analytics/weak-topics?threshold=6&min_attempts=2`

- **Request:** optional query parameters `threshold` (0–10, default 6) and
  `min_attempts` (minimum 1, default 2).
- **Response (200):**

  ```json
  [{"topic": "Databases", "role": "Python Backend Developer", "attempts": 3, "average_score": 5.7, "last_score": 5.0, "updated_at": "2026-01-15T10:10:00Z"}]
  ```

### `GET /analytics/skills`

- **Request:** no body.
- **Response (200):**

  ```json
  {"correctness": 7.1, "relevance": 7.8, "depth": 6.4, "clarity": 8.2}
  ```

## Error statuses

- `401` missing/invalid token or invalid login
- `404` resource missing or session not owned by the current user
- `409` duplicate account/answer or invalid session state
- `413` oversized transcription request
- `422` invalid request, upload, or audio without usable speech
- `429` route rate limit exceeded
- `502` failed question generation, evaluation, transcription, or report generation
- `503` transcription tools/provider unavailable
