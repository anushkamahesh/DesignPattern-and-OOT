from typing import Any, Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.infrastructure.persistence.models import CommandLogRow


class CommandLogRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def insert(
        self,
        command_type: str,
        device_id: UUID,
        payload: dict[str, Any],
        status: str,
        error_message: Optional[str] = None,
    ) -> CommandLogRow:
        row = CommandLogRow(
            command_type=command_type,
            device_id=device_id,
            payload=dict(payload or {}),
            status=status,
            error_message=error_message,
        )
        try:
            self._session.add(row)
            self._session.commit()
            self._session.refresh(row)
        except Exception:
            self._session.rollback()
            raise
        return row

    def list_recent(self, limit: int = 50) -> Sequence[CommandLogRow]:
        return self._session.scalars(
            select(CommandLogRow).order_by(CommandLogRow.created_at.desc()).limit(limit)
        ).all()