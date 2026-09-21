"""audit subject without FK (audit must survive subject deletion)

Revision ID: 2b3c4d5e6f7a
Revises: 1b2c3d4e5f6a
"""
from typing import Sequence, Union

from alembic import op


revision: str = '2b3c4d5e6f7a'
down_revision: Union[str, None] = '1b2c3d4e5f6a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    fks = [fk["name"] for fk in __import__("sqlalchemy").inspect(conn).get_foreign_keys("audit_logs")]
    with op.batch_alter_table("audit_logs") as batch:
        for name in fks:
            if name:
                batch.drop_constraint(name, type_="foreignkey")


def downgrade() -> None:
    with op.batch_alter_table("audit_logs") as batch:
        batch.create_foreign_key("fk_audit_logs_user_id", "users", ["user_id"], ["id"], ondelete="SET NULL")
