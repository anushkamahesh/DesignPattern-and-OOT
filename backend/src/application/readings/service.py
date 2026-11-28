from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from src.application.readings.dto import ReadingDto
from src.domain.events.bus import EventBus
from src.domain.events.events import ReadingCreated
from src.domain.sensors.reading import Reading
from src.infrastructure.adapters.sensors.selector import select_sensor_adapter
from src.infrastructure.persistence.reading_repository import ReadingRepository


class DeviceNotFoundError(LookupError):
    """The requested device does not exist."""


class AdapterError(ValueError):
    """The adapter could not produce a reading for this device."""


def _to_dto(row) -> ReadingDto:
    return ReadingDto(
        device_id=row.device_id,
        value=float(row.value),
        unit=row.unit,
        source=row.source,
        recorded_at=row.recorded_at,
    )


class ReadingIngest:
    """The only writer of sensor_readings, and the only publisher of reading.created.
    A manual read, the simulation sampler and a translated MQTT payload all end in
    _store, so they share one publish rule."""

    def __init__(self, repo: ReadingRepository, bus: Optional[EventBus] = None) -> None:
        self._repo = repo
        self._bus = bus

    def _require_device(self, device_id: UUID):
        device = self._repo.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(str(device_id))
        return device

    def _store(self, device, reading: Reading) -> ReadingDto:
        # Copy what the event needs before the insert commits and expires the ORM row.
        tracking = device.tracking_enabled
        location_id = device.location_id
        zone_id = device.zone_id
        row = self._repo.insert(reading)
        # With tracking off the row is stored, but no live event is published.
        if self._bus is not None and tracking:
            self._bus.publish(
                ReadingCreated(
                    device_id=row.device_id,
                    value=float(row.value),
                    unit=row.unit,
                    source=row.source,
                    recorded_at=row.recorded_at,
                    location_id=location_id,
                    zone_id=zone_id,
                )
            )
        return _to_dto(row)

    def record_read(self, device_id: UUID, now: datetime | None = None) -> ReadingDto:
        now = now or datetime.now(timezone.utc)
        device = self._require_device(device_id)
        try:
            adapter = select_sensor_adapter(device.default_config or {})
            reading = adapter.read(
                device.id, device.device_type, device.default_config or {}, now
            )
        except ValueError as exc:
            raise AdapterError(str(exc)) from exc
        return self._store(device, reading)

    def record_translated(self, reading: Reading) -> ReadingDto:
        """Persists an already-translated reading, e.g. the MQTT adapter's output.
        Phase 12's subscriber calls this."""
        device = self._require_device(reading.device_id)
        return self._store(device, reading)

    def list_recent(self, device_id: UUID, limit: int = 50) -> list[ReadingDto]:
        return [_to_dto(r) for r in self._repo.list_recent(device_id, limit)]

    def latest(self, device_id: UUID) -> ReadingDto | None:
        row = self._repo.get_latest(device_id)
        return _to_dto(row) if row else None