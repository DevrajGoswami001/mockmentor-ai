"""Create one rubric evaluation per answer.

Revision ID: 0005_evaluations
Revises: 0004_answers
"""

from alembic import op
import sqlalchemy as sa

revision = "0005_evaluations"
down_revision = "0004_answers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the validated answer evaluation table."""
    op.create_table(
        "evaluations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "answer_id",
            sa.Integer(),
            sa.ForeignKey("answers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("correctness", sa.Float(), nullable=False),
        sa.Column("relevance", sa.Float(), nullable=False),
        sa.Column("depth", sa.Float(), nullable=False),
        sa.Column("clarity", sa.Float(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("strengths", sa.JSON(), nullable=False),
        sa.Column("weaknesses", sa.JSON(), nullable=False),
        sa.Column("missing_points", sa.JSON(), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=False),
        sa.Column("improved_answer_example", sa.Text(), nullable=False),
        sa.Column(
            "followup_recommended",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("prompt_version", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("answer_id", name="uq_evaluations_answer_id"),
        sa.CheckConstraint(
            "correctness BETWEEN 0 AND 10 AND relevance BETWEEN 0 AND 10 "
            "AND depth BETWEEN 0 AND 10 AND clarity BETWEEN 0 AND 10 "
            "AND overall_score BETWEEN 0 AND 10",
            name="ck_evaluations_scores_0_to_10",
        ),
    )


def downgrade() -> None:
    """Remove persisted evaluations."""
    op.drop_table("evaluations")
