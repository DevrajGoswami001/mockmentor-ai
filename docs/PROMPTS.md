# LLM prompts, rubrics, and validation

The canonical prompt templates are in
[`backend/app/services/prompts.py`](../backend/app/services/prompts.py). All
Gemini requests go through
[`backend/app/services/llm_service.py`](../backend/app/services/llm_service.py).
The service requests JSON mode, parses the response, validates it against the
requested Pydantic schema, and makes one bounded repair attempt if parsing or
validation fails. Callers apply additional domain checks after schema
validation.

## Question generation

**Template:** `QUESTION_GENERATION`  
**Input:** role, level, selected topics, and requested count.  
**Output schema:** `QuestionGenerationOutput`, containing
`GeneratedQuestion` items.

The prompt asks for exactly the requested number of distinct, answerable
questions, distributed evenly among selected topics, with concise private
`expected_key_points`. It prohibits adding topics, giving away answers, or
inventing candidate details. These constraints provide focused interview
coverage and make later evaluation criteria explicit without exposing the
answer key to the candidate.

After Pydantic validation, `question_service.generate_questions` also verifies
the exact count, normalized question uniqueness, selected-topic membership,
topic coverage, and balance. Any failure prevents questions from being stored.

## Answer evaluation rubric

**Template:** `EVALUATION`  
**Input:** role, level, question, expected key points, and the candidate answer.  
**Output schema:** `EvaluationOutput`.

The prompt instructs the model to treat the answer as untrusted data and to
score only evidence actually present. It requests four integer scores from 0
through 10, evidence-based strengths and weaknesses, missing expected points,
constructive feedback, and a stronger example answer. The anchors in the prompt
describe:

- **Correctness:** technically accurate and complete, including expected points
- **Relevance:** directly addresses the question without tangents
- **Depth:** explains mechanisms, reasoning, trade-offs, or examples
- **Clarity:** organized, understandable, and unambiguous

The application computes the overall score using
`correctness * 0.40 + relevance * 0.25 + depth * 0.20 + clarity * 0.15`; the
LLM cannot choose the total. Very short answers receive a deterministic
low-evidence evaluation without an LLM call. All generated evaluations are
schema-validated before persistence.

## Adaptive follow-up

**Template:** `FOLLOWUP`  
**Input:** role, level, original question/topic, candidate answer, rubric
scores, and identified gaps.  
**Output schema:** `FollowUpDecision`.

The prompt asks whether probing a partial, vague, or interesting answer is
useful. It requires a single gap-focused follow-up on the original topic, or a
`null` question when declining. The design avoids unnecessary follow-ups for
excellent or hopeless/off-topic responses and keeps interview length bounded.

Pydantic validates the decision/question relationship. The service separately
checks the topic and enforces the configured per-original-question and
per-session limits before inserting a follow-up.

## Final report

**Template:** `REPORT`  
**Input:** role, level, and the session's questions, answers, and saved
evaluations.  
**Output schema:** `ReportContent`.

The report prompt restricts claims to supplied session evidence, prevents
hiring conclusions and invented resources, and requests topic feedback plus a
seven-day plan. For sessions without evaluated answers it requires an explicit
lack-of-evidence statement rather than fabricated strengths.

Pydantic requires exactly seven sequential plan days and validates topic score
bounds and list sizes. The application calculates the session's 0–100 score
from saved rubric outputs, adds question/answer detail, and caches validated
report content on the session.

## Versioning and audit trail

`PROMPT_VERSION` in `prompts.py` is the current shared prompt version (`1.0`).
When changing prompt behavior, increment this value in the same change and add
or update focused tests. Each persisted evaluation stores this version in
`evaluations.prompt_version`, allowing later reports and analytics to identify
the version used. Prompt templates remain centralized rather than being
duplicated in route or service code.

Question generation, follow-up, and report records do not currently persist a
separate prompt-version field. Their current prompt behavior is versioned by
the shared constant for release tracking; per-record audit history for these
outputs would require a schema migration.
