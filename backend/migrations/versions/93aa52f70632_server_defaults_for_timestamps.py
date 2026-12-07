"""server defaults for timestamps

Revision ID: 93aa52f70632
Revises: 577083345e15
Create Date: 2026-08-15 18:25:37.742764

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '93aa52f70632'
down_revision: Union[str, Sequence[str], None] = '577083345e15'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade():
    for table, column in [
        ("words", "created_at"),
        ("users", "created_at"),
        ("sessions", "started_at"),
        ("attempts", "created_at"),
        ("user_word_progress", "started_at"),
    ]:
        op.alter_column(table, column,
                        server_default=sa.text("now()"),
                        existing_type=sa.DateTime(), nullable=False)


def downgrade():
    for table, column in [
        ("user_word_progress", "started_at"),
        ("attempts", "created_at"),
        ("sessions", "started_at"),
        ("users", "created_at"),
        ("words", "created_at"),
    ]:
        op.alter_column(table, column,
                        server_default=None,
                        existing_type=sa.DateTime(), nullable=False)