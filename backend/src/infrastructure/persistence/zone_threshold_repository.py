from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.infrastructure.persistence.models import ZoneRow


class ZoneThresholdRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_moisture_low(self, zone_id: UUID) -> Optional[float]:
        value = self._session.scalars(
            select(ZoneRow.moisture_threshold_low).where(ZoneRow.id == zone_id)
        ).first()
        return float(value) if value is not None else None