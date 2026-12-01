"""Create the role catalog.

Revision ID: 0002_roles
Revises: 0001_users
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_roles"
down_revision = "0001_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the roles table."""
    op.create_table(
        "roles",
        sa.Column("id", sa.String(length=80), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False, unique=True),
        sa.Column("topics", sa.JSON(), nullable=False),
    )


def downgrade() -> None:
    """Drop the roles table."""
    op.drop_table("roles")
