"""Store session and cached report scores on the 0-10 scale.

Revision ID: 0010_session_score_scale
Revises: 0009_interview_mode
"""

from alembic import op
import sqlalchemy as sa

revision = "0010_session_score_scale"
down_revision = "0009_interview_mode"
branch_labels = None
depends_on = None


def _scale_cached_topic_scores(factor: float) -> None:
    bind = op.get_bind()
    sessions = sa.table(
        "interview_sessions",
        sa.column("id", sa.Integer),
        sa.column("report_data", sa.JSON),
    )
    rows = bind.execute(
        sa.select(sessions.c.id, sessions.c.report_data)
    ).all()

    for session_id, report_data in rows:
        if not isinstance(report_data, dict):
            continue
        topics = report_data.get("topic_wise_feedback")
        if not isinstance(topics, list):
            continue

        updated = False
        for topic in topics:
            if not isinstance(topic, dict):
                continue
            score = topic.get("score")
            if isinstance(score, (int, float)) and not isinstance(score, bool):
                topic["score"] = round(float(score) * factor, 1)
                updated = True
        if updated:
            bind.execute(
                sessions.update()
                .where(sessions.c.id == session_id)
                .values(report_data=report_data)
            )


def upgrade() -> None:
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.alter_column(
            "overall_score",
            existing_type=sa.Integer(),
            type_=sa.Float(),
            existing_nullable=True,
        )

    op.execute(
        sa.text(
            "UPDATE interview_sessions "
            "SET overall_score = overall_score / 10.0 "
            "WHERE overall_score IS NOT NULL"
        )
    )
    _scale_cached_topic_scores(0.1)


def downgrade() -> None:
    _scale_cached_topic_scores(10.0)
    op.execute(
        sa.text(
            "UPDATE interview_sessions "
            "SET overall_score = overall_score * 10.0 "
            "WHERE overall_score IS NOT NULL"
        )
    )
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.alter_column(
            "overall_score",
            existing_type=sa.Float(),
            type_=sa.Integer(),
            existing_nullable=True,
            postgresql_using="ROUND(overall_score * 10)::INTEGER",
        )
