from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar, Optional
from uuid import UUID

# Plain event objects. Each one carries the device's location_id and zone_id as they
# were when it was published; both are None for an unassigned device.


@dataclass(frozen=True)
class ReadingCreated:
    name: ClassVar[str] = "reading.created"
    device_id: UUID
    value: float
    unit: str
    source: str
    recorded_at: datetime
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None


@dataclass(frozen=True)
class ThresholdCrossed:
    name: ClassVar[str] = "threshold.crossed"
    moisture: float
    threshold_low: float
    device_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None


@dataclass(frozen=True)
class CommandFailed:
    name: ClassVar[str] = "command.failed"
    command_type: str
    message: str
    device_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None


@dataclass(frozen=True)
class ActuatorStateChanged:
    name: ClassVar[str] = "state.changed"
    state: str
    previous_state: str
    device_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None

@dataclass(frozen=True)
class AlertCreated:
    name: ClassVar[str] = "alert.created"
    alert_id: UUID
    event_type: str
    severity: str
    message: str
    status: str
    created_at: datetime
    device_id: Optional[UUID] = None
    location_id: Optional[UUID] = None
    zone_id: Optional[UUID] = None