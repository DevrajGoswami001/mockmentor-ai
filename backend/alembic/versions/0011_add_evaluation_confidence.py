"""Persist evaluation confidence.

Revision ID: 0011_evaluation_confidence
Revises: 0010_session_score_scale
"""

from alembic import op
import sqlalchemy as sa

revision = "0011_evaluation_confidence"
down_revision = "0010_session_score_scale"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("evaluations") as batch_op:
        batch_op.add_column(
            sa.Column(
                "confidence",
                sa.String(length=10),
                nullable=False,
                server_default="medium",
            )
        )
        batch_op.create_check_constraint(
            "ck_evaluations_confidence",
            "confidence IN ('high', 'medium', 'low')",
        )


def downgrade() -> None:
    with op.batch_alter_table("evaluations") as batch_op:
        batch_op.drop_constraint("ck_evaluations_confidence", type_="check")
        batch_op.drop_column("confidence")
