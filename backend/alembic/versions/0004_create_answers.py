"""Create interview answers.

Revision ID: 0004_answers
Revises: 0003_interviews
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_answers"
down_revision = "0003_interviews"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the answers table and its ownership indexes."""
    op.create_table(
        "answers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "question_id",
            sa.Integer(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "session_id",
            sa.Integer(),
            sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("audio_path", sa.String(length=512), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column(
            "input_type",
            sa.String(length=10),
            nullable=False,
            server_default="text",
        ),
        sa.Column("time_taken_seconds", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("question_id", name="uq_answers_question_id"),
    )
    op.create_index("ix_answers_session_id", "answers", ["session_id"])
    op.create_index("ix_answers_user_id", "answers", ["user_id"])


def downgrade() -> None:
    """Remove answers and their indexes."""
    op.drop_index("ix_answers_user_id", table_name="answers")
    op.drop_index("ix_answers_session_id", table_name="answers")
    op.drop_table("answers")
