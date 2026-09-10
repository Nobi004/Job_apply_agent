"""Add company_name and discovery_source to contacts.

Revision ID: 005
Revises: 001_canonical
Create Date: 2026-08-26
"""
from alembic import op
import sqlalchemy as sa

revision = "005"
down_revision = "001_canonical"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("contacts", sa.Column("company_name", sa.Text))
    op.add_column("contacts", sa.Column("discovery_source", sa.Text, server_default="manual"))


def downgrade() -> None:
    op.drop_column("contacts", "discovery_source")
    op.drop_column("contacts", "company_name")
