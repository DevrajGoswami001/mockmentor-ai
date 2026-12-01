"""Track whether an interview question is pending, answered, or skipped.

Revision ID: 0007_question_status
Revises: 0006_analytics_reports
"""

from alembic import op
import sqlalchemy as sa

revision = "0007_question_status"
down_revision = "0006_analytics_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add question status and mark questions with saved answers as answered."""
    op.add_column(
        "questions",
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
    )
    op.execute(
        """
        UPDATE questions
        SET status = 'answered'
        WHERE EXISTS (
            SELECT 1 FROM answers
            WHERE answers.question_id = questions.id
        )
        """
    )


def downgrade() -> None:
    """Remove question status tracking."""
    op.drop_column("questions", "status")
