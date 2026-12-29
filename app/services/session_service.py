"""Persistent server-side guest session service backed by PostgreSQL."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    generate_opaque_session_token,
    hash_session_token,
    is_valid_opaque_token_format,
)
from app.models.guest_session import GuestSession


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class GuestSessionService:
    """Manages server-side creation, expiry, throttling touches, and revocation of guest sessions."""

    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    def create_session(self) -> tuple[str, GuestSession]:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=self.settings.SESSION_COOKIE_TTL_SECONDS)
        raw_token, token_hash = generate_opaque_session_token()
        record = GuestSession(
            id=str(uuid.uuid4()),
            token_hash=token_hash,
            created_at=now,
            last_seen_at=now,
            expires_at=expires_at,
            revoked_at=None,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return raw_token, record

    def get_active_session(self, raw_token: str | None) -> GuestSession | None:
        if not is_valid_opaque_token_format(raw_token):
            return None
        assert raw_token is not None
        token_hash = hash_session_token(raw_token)
        stmt = select(GuestSession).where(GuestSession.token_hash == token_hash)
        record = self.db.scalar(stmt)
        if record is None:
            return None
        now = datetime.now(timezone.utc)
        if record.revoked_at is not None:
            return None
        if _ensure_utc(record.expires_at) <= now:
            return None

        # Only update last_seen_at periodically to keep free-tier DB writes low
        if (now - _ensure_utc(record.last_seen_at)).total_seconds() >= self.settings.SESSION_TOUCH_INTERVAL_SECONDS:
            record.last_seen_at = now
            self.db.commit()
            self.db.refresh(record)
        return record

    def revoke_session(self, raw_token: str | None) -> bool:
        if not is_valid_opaque_token_format(raw_token):
            return False
        assert raw_token is not None
        token_hash = hash_session_token(raw_token)
        stmt = select(GuestSession).where(GuestSession.token_hash == token_hash)
        record = self.db.scalar(stmt)
        if record is None or record.revoked_at is not None:
            return False
        record.revoked_at = datetime.now(timezone.utc)
        self.db.commit()
        return True
