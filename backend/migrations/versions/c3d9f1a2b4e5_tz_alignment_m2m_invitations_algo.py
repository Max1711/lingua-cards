"""tz alignment: word_categories m2m, invitations, algorithm_settings, session_items, attempt fields

ТЗ: п. 3.3 (m2m категории), п. 2 (invitations), п. 6/10/11 (algorithm_settings),
п. 11 (session_items), п. 6.2/11 (idempotency_key, answer_payload), п. 6.3 (control_review_at).

Revision ID: c3d9f1a2b4e5
Revises: 79e8bc72dcfe
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


# revision identifiers, used by Alembic.
revision: str = 'c3d9f1a2b4e5'
down_revision: Union[str, Sequence[str], None] = '79e8bc72dcfe'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- categories.description
    op.add_column('categories', sa.Column('description', sa.Text(), nullable=True))

    # --- words.external_ref (стабильный ключ импорта, ТЗ п.3.4)
    op.add_column('words', sa.Column('external_ref', sa.String(120), nullable=True))
    op.create_index('ix_words_external_ref', 'words', ['external_ref'])

    # --- word_categories (many-to-many, ТЗ п.3.3)
    op.create_table(
        'word_categories',
        sa.Column('word_id', sa.Integer(), sa.ForeignKey('words.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('category_id', sa.Integer(), sa.ForeignKey('categories.id', ondelete='CASCADE'), primary_key=True),
    )
    # перенос существующей связи 1:m в m2m
    op.execute("INSERT INTO word_categories (word_id, category_id) SELECT id, category_id FROM words")

    # --- invitations (ТЗ п.2) — таблица уже могла быть создана ранее; защищаемся
    op.execute("""
        CREATE TABLE IF NOT EXISTS invitations (
            id SERIAL PRIMARY KEY,
            email VARCHAR(255) NOT NULL,
            token_hash VARCHAR(255) NOT NULL UNIQUE,
            expires_at TIMESTAMP NOT NULL,
            used_at TIMESTAMP,
            created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TIMESTAMP NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_invitations_email ON invitations (email)")

    # --- user_word_progress: control_review_at / last_reviewed_at + уникальность
    op.add_column('user_word_progress', sa.Column('control_review_at', sa.TIMESTAMP(), nullable=True))
    op.add_column('user_word_progress', sa.Column('last_reviewed_at', sa.TIMESTAMP(), nullable=True))
    op.create_unique_constraint('uq_progress_user_word', 'user_word_progress', ['user_id', 'word_id'])

    # --- attempts: answer_payload / idempotency_key (ТЗ п.6.2, 11)
    op.add_column('attempts', sa.Column('answer_payload', JSONB(), nullable=True))
    op.add_column('attempts', sa.Column('idempotency_key', sa.String(64), nullable=True))
    op.create_unique_constraint('uq_attempt_idempotency', 'attempts', ['idempotency_key'])

    # --- algorithm_settings (ТЗ п.6, 10, 11)
    op.create_table(
        'algorithm_settings',
        sa.Column('id', sa.Integer(), primary_key=True, unique=True),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('stage_intervals_min', JSONB(), nullable=False, server_default=sa.text(
            "'{\"2\":15,\"3\":120,\"4\":1440,\"5\":5760,\"6\":10080,\"7\":20160,\"8\":43200,\"9\":43200}'::jsonb")),
        sa.Column('failure_transitions', JSONB(), nullable=False, server_default=sa.text(
            "'{\"1\":1,\"2\":2,\"3\":2,\"4\":2,\"5\":3,\"6\":4,\"7\":5,\"8\":5,\"9\":5}'::jsonb")),
        sa.Column('monthly_sampling', JSONB(), nullable=False, server_default=sa.text(
            "'{\"percent\":10,\"min\":5,\"period_days\":30}'::jsonb")),
        sa.Column('daily_limits', JSONB(), nullable=False, server_default=sa.text(
            "'{\"new_words\":10,\"reviews\":50}'::jsonb")),
        sa.Column('marked_known_days', sa.Integer(), nullable=False, server_default='30'),
        sa.Column('expansion_policy', sa.String(10), nullable=False, server_default='next'),
        sa.Column('updated_at', sa.TIMESTAMP(), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=True),
    )
    op.execute("INSERT INTO algorithm_settings (id) VALUES (1) ON CONFLICT DO NOTHING")

    # --- sessions: status / selected_category_id / requested_size (ТЗ п.5.1)
    op.add_column('sessions', sa.Column('status', sa.String(16), nullable=False, server_default='active'))
    op.add_column('sessions', sa.Column('selected_category_id', sa.Integer(),
                                        sa.ForeignKey('categories.id'), nullable=True))
    op.add_column('sessions', sa.Column('requested_size', sa.Integer(), nullable=True))

    # --- session_items (ТЗ п.11.1)
    op.create_table(
        'session_items',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('session_id', sa.Integer(), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('word_id', sa.Integer(), sa.ForeignKey('words.id', ondelete='CASCADE'), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('item_status', sa.String(16), nullable=False, server_default='pending'),
        sa.Column('was_marked_known', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('test_result', sa.String(16), nullable=True),
        sa.Column('from_expansion', sa.Boolean(), nullable=False, server_default='false'),
        sa.UniqueConstraint('session_id', 'word_id', name='uq_session_word'),
    )
    # перенос word_ids из JSONB в таблицу элементов
    op.execute("""
        INSERT INTO session_items (session_id, word_id, position)
        SELECT s.id, (value)::int, (row_number() OVER (PARTITION BY s.id))::int - 1
        FROM sessions s, jsonb_array_elements_text(s.word_ids) AS value
    """)


def downgrade() -> None:
    op.drop_table('session_items')
    op.drop_column('sessions', 'requested_size')
    op.drop_column('sessions', 'selected_category_id')
    op.drop_column('sessions', 'status')
    op.drop_table('algorithm_settings')
    op.drop_constraint('uq_attempt_idempotency', 'attempts', type_='unique')
    op.drop_column('attempts', 'idempotency_key')
    op.drop_column('attempts', 'answer_payload')
    op.drop_constraint('uq_progress_user_word', 'user_word_progress', type_='unique')
    op.drop_column('user_word_progress', 'last_reviewed_at')
    op.drop_column('user_word_progress', 'control_review_at')
    op.drop_table('invitations')
    op.drop_table('word_categories')
    op.drop_index('ix_words_external_ref', table_name='words')
    op.drop_column('words', 'external_ref')
    op.drop_column('categories', 'description')
