"""Add role-based and resume-only interview modes.

Revision ID: 0009_interview_mode
Revises: 0008_resumes
"""

from alembic import op
import sqlalchemy as sa

revision = "0009_interview_mode"
down_revision = "0008_resumes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add a mode column defaulting all existing sessions to role-based."""
    op.add_column(
        "interview_sessions",
        sa.Column(
            "mode",
            sa.String(length=20),
            server_default="role",
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove interview mode."""
    op.drop_column("interview_sessions", "mode")
