"""Email identity and immediate principal signup support.

Revision ID: 0005_principal_email
Revises: 0004_reg_requests
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_principal_email"
down_revision = "0004_reg_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("email", sa.String(length=254), nullable=True))
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.add_column("registration_requests", sa.Column("email", sa.String(length=254), nullable=True))
    op.create_index(
        "ix_registration_requests_email", "registration_requests", ["email"], unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_registration_requests_email", table_name="registration_requests")
    op.drop_column("registration_requests", "email")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_column("users", "email")
