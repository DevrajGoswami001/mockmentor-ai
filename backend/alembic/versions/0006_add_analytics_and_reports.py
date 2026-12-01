"""Add topic statistics and cached session reports.

Revision ID: 0006_analytics_reports
Revises: 0005_evaluations
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_analytics_reports"
down_revision = "0005_evaluations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the incremental topic statistics table and report cache column."""
    op.create_table(
        "topic_stats",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("topic", sa.String(length=160), nullable=False),
        sa.Column("role", sa.String(length=160), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("average_score", sa.Float(), nullable=False),
        sa.Column("last_score", sa.Float(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "user_id",
            "role",
            "topic",
            name="uq_topic_stats_user_role_topic",
        ),
    )
    op.create_index("ix_topic_stats_user_id", "topic_stats", ["user_id"])
    op.add_column(
        "interview_sessions",
        sa.Column("report_data", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    """Remove cached reports and incremental topic statistics."""
    op.drop_column("interview_sessions", "report_data")
    op.drop_index("ix_topic_stats_user_id", table_name="topic_stats")
    op.drop_table("topic_stats")
