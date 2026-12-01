"""Compare evaluator scores with a small hand-labelled JSON sample set."""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.answer import Answer
from app.models.interview_session import InterviewSession
from app.models.question import Question
from app.services.evaluation_service import evaluate_answer


def _pearson_correlation(left: list[float], right: list[float]) -> float | None:
    """Return Pearson correlation, or None when the sample has no variance."""
    if len(left) < 2 or len(left) != len(right):
        return None
    left_mean = sum(left) / len(left)
    right_mean = sum(right) / len(right)
    left_variance = sum((value - left_mean) ** 2 for value in left)
    right_variance = sum((value - right_mean) ** 2 for value in right)
    denominator = math.sqrt(left_variance * right_variance)
    if denominator == 0:
        return None
    covariance = sum(
        (left_value - left_mean) * (right_value - right_mean)
        for left_value, right_value in zip(left, right, strict=True)
    )
    return covariance / denominator


def _evaluate_samples(sample_file: Path) -> tuple[list[float], list[float]]:
    """Run the evaluator for each validated sample and collect paired scores."""
    payload: Any = json.loads(sample_file.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict) or not isinstance(payload.get("samples"), list):
        raise ValueError("Sample JSON must contain a 'samples' list")

    role = payload.get("role", "Software Engineer")
    level = payload.get("level", "intermediate")
    human_scores: list[float] = []
    ai_scores: list[float] = []
    for index, sample in enumerate(payload["samples"], start=1):
        if not isinstance(sample, dict):
            raise ValueError(f"Sample {index} must be a JSON object")
        question_text = sample.get("question")
        answer_text = sample.get("answer")
        my_score = sample.get("my_score")
        if not isinstance(question_text, str) or not question_text.strip():
            raise ValueError(f"Sample {index} needs a non-empty question")
        if not isinstance(answer_text, str):
            raise ValueError(f"Sample {index} needs an answer string")
        if (
            isinstance(my_score, bool)
            or not isinstance(my_score, (int, float))
            or not 0 <= my_score <= 10
        ):
            raise ValueError(f"Sample {index} my_score must be between 0 and 10")

        interview = InterviewSession(
            role=role,
            level=level,
            topics=["General"],
            total_questions=1,
            mode="role",
        )
        question = Question(
            text=question_text,
            topic="General",
            difficulty="medium",
            order_index=0,
            source="role",
            expected_key_points=sample.get("expected_key_points", []),
            session=interview,
        )
        answer = Answer(text=answer_text, question=question)
        evaluation = evaluate_answer(answer)
        human_scores.append(float(my_score))
        ai_scores.append(float(evaluation.overall_score))
        print(
            f"Sample {index}: labeled={my_score:.1f}, "
            f"AI={evaluation.overall_score:.1f}"
        )
    if not human_scores:
        raise ValueError("Sample JSON must contain at least one sample")
    return human_scores, ai_scores


def main() -> None:
    """Run the calibration and report correlation and mean score difference."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--samples",
        type=Path,
        default=Path(__file__).with_name("eval_samples.json"),
        help="Path to a JSON file containing labeled evaluation samples",
    )
    args = parser.parse_args()

    human_scores, ai_scores = _evaluate_samples(args.samples)
    correlation = _pearson_correlation(human_scores, ai_scores)
    mean_absolute_difference = sum(
        abs(ai_score - human_score)
        for human_score, ai_score in zip(human_scores, ai_scores, strict=True)
    ) / len(human_scores)
    print(
        "Pearson correlation: "
        + ("n/a (need at least two varied samples)" if correlation is None else f"{correlation:.3f}")
    )
    print(f"Mean absolute difference: {mean_absolute_difference:.2f}")


if __name__ == "__main__":
    main()
