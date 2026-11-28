from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from src.application.alerts.dto import AlertDto

STATUS_FILTERS = ("active", "resolved", "all")


class InvalidAlertFilterError(ValueError):
    """A query filter has a value the API does not accept."""


def to_alert_dto(row) -> AlertDto:
    return AlertDto(
        id=row.id,
        location_id=row.location_id,
        zone_id=row.zone_id,
        device_id=row.device_id,
        severity=row.severity,
        message=row.message,
        event_type=row.event_type,
        status=row.status,
        created_at=row.created_at,
    )


class AlertService:
    def __init__(self, repo) -> None:
        self._repo = repo

    def list_alerts(
        self,
        status: str = "active",
        limit: int = 50,
        since: Optional[datetime] = None,
        location_id: Optional[UUID] = None,
        zone_id: Optional[UUID] = None,
    ) -> list[AlertDto]:
        if status not in STATUS_FILTERS:
            raise InvalidAlertFilterError(f"status must be one of: {', '.join(STATUS_FILTERS)}")
        rows = self._repo.list_alerts(
            status=None if status == "all" else status,
            limit=limit,
            since=since,
            location_id=location_id,
            zone_id=zone_id,
        )
        return [to_alert_dto(r) for r in rows]