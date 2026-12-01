"""Separate role and resume topic statistics.

Revision ID: 0012_topic_stat_source
Revises: 0011_evaluation_confidence
"""

from alembic import op
import sqlalchemy as sa

revision = "0012_topic_stat_source"
down_revision = "0011_evaluation_confidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("topic_stats") as batch_op:
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=10),
                nullable=False,
                server_default="role",
            )
        )
        batch_op.drop_constraint("uq_topic_stats_user_role_topic", type_="unique")
        batch_op.create_unique_constraint(
            "uq_topic_stats_user_role_topic_source",
            ["user_id", "role", "topic", "source"],
        )
        batch_op.create_check_constraint(
            "ck_topic_stats_source",
            "source IN ('role', 'resume')",
        )


def downgrade() -> None:
    with op.batch_alter_table("topic_stats") as batch_op:
        batch_op.drop_constraint("ck_topic_stats_source", type_="check")
        batch_op.drop_constraint(
            "uq_topic_stats_user_role_topic_source",
            type_="unique",
        )
        batch_op.drop_column("source")
        batch_op.create_unique_constraint(
            "uq_topic_stats_user_role_topic",
            ["user_id", "role", "topic"],
        )
