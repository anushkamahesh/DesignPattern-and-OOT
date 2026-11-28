from datetime import datetime
from typing import Optional, Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.infrastructure.persistence.models import AlertRow


class AlertRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def insert(
        self,
        *,
        event_type: str,
        severity: str,
        message: str,
        device_id: Optional[UUID] = None,
        location_id: Optional[UUID] = None,
        zone_id: Optional[UUID] = None,
    ) -> AlertRow:
        row = AlertRow(
            event_type=event_type,
            severity=severity,
            message=message,
            status="active",
            device_id=device_id,
            location_id=location_id,
            zone_id=zone_id,
        )
        try:
            self._session.add(row)
            self._session.commit()
            self._session.refresh(row)
        except Exception:
            self._session.rollback()
            raise
        return row

    def list_alerts(
        self,
        *,
        status: Optional[str],
        limit: int,
        since: Optional[datetime],
        location_id: Optional[UUID],
        zone_id: Optional[UUID],
    ) -> Sequence[AlertRow]:
        stmt = select(AlertRow)
        if status is not None:
            stmt = stmt.where(AlertRow.status == status)
        if since is not None:
            stmt = stmt.where(AlertRow.created_at >= since)
        if location_id is not None:
            stmt = stmt.where(AlertRow.location_id == location_id)
        if zone_id is not None:
            stmt = stmt.where(AlertRow.zone_id == zone_id)
        stmt = stmt.order_by(AlertRow.created_at.desc()).limit(limit)
        return self._session.scalars(stmt).all()