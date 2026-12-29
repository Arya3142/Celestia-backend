"""Add guest_sessions table for persistent HttpOnly cookie sessions.

Revision ID: 0002_guest_sessions
Revises: 0001_initial_schema
Create Date: 2026-12-29 06:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_guest_sessions"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guest_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_guest_sessions_token_hash"),
    )
    op.create_index("ix_guest_sessions_token_hash", "guest_sessions", ["token_hash"])
    op.create_index("ix_guest_sessions_expires_at", "guest_sessions", ["expires_at"])
    op.create_index("ix_guest_sessions_revoked_at", "guest_sessions", ["revoked_at"])
    op.create_index(
        "ix_guest_sessions_active_lookup",
        "guest_sessions",
        ["token_hash", "revoked_at", "expires_at"],
    )


def downgrade() -> None:
    op.drop_table("guest_sessions")
