from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class AlertDto(BaseModel):
    id: UUID
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None
    device_id: Optional[UUID] = None
    severity: str  # "info" | "warning" | "critical"
    message: str
    event_type: str  # e.g. "threshold.crossed", "command.failed", "state.changed"
    status: str  # "active" | "resolved"
    created_at: datetime