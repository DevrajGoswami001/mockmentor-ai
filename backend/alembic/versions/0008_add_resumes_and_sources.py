"""Add user resumes and resume question metadata.

Revision ID: 0008_resumes
Revises: 0007_question_status
"""

from alembic import op
import sqlalchemy as sa

revision = "0008_resumes"
down_revision = "0007_question_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create resume storage and link sessions/questions to resume context."""
    op.create_table(
        "resumes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("parsed_profile", sa.JSON(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"], unique=False)
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.add_column(sa.Column("resume_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "resume_question_ratio",
                sa.Integer(),
                server_default="0",
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            "fk_interview_sessions_resume_id_resumes",
            "resumes",
            ["resume_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.add_column(
        "questions",
        sa.Column(
            "source",
            sa.String(length=20),
            server_default="role",
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Remove resume metadata and question source."""
    op.drop_column("questions", "source")
    with op.batch_alter_table("interview_sessions") as batch_op:
        batch_op.drop_constraint(
            "fk_interview_sessions_resume_id_resumes",
            type_="foreignkey",
        )
        batch_op.drop_column("resume_question_ratio")
        batch_op.drop_column("resume_id")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")
