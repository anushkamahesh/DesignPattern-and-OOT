from __future__ import annotations

from typing import Any, Optional

from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged, AlertCreated, ReadingCreated


def _s(value: Any) -> Optional[str]:
    return None if value is None else str(value)


class WebSocketSubscriber:
    """Forwards bus events to the dashboard as {"type", "payload"} messages. It only
    translates events into JSON: alerts, thresholds and commands are decided elsewhere."""

    def __init__(self, manager) -> None:
        self._manager = manager

    def register(self, bus: EventBus) -> None:
        bus.subscribe(ReadingCreated, self.on_reading_created)
        bus.subscribe(AlertCreated, self.on_alert_created)
        bus.subscribe(ActuatorStateChanged, self.on_state_changed)

    def _send(self, message_type: str, payload: dict) -> None:
        self._manager.broadcast({"type": message_type, "payload": payload})

    def on_reading_created(self, e: ReadingCreated) -> None:
        self._send(
            "reading.created",
            {
                "device_id": _s(e.device_id),
                "value": e.value,
                "unit": e.unit,
                "source": e.source,
                "recorded_at": e.recorded_at.isoformat(),
                "location_id": _s(e.location_id),
                "zone_id": _s(e.zone_id),
            },
        )

    def on_alert_created(self, e: AlertCreated) -> None:
        self._send(
            "alert.created",
            {
                "id": _s(e.alert_id),
                "event_type": e.event_type,
                "severity": e.severity,
                "message": e.message,
                "status": e.status,
                "created_at": e.created_at.isoformat(),
                "device_id": _s(e.device_id),
                "location_id": _s(e.location_id),
                "zone_id": _s(e.zone_id),
            },
        )

    def on_state_changed(self, e: ActuatorStateChanged) -> None:
        self._send(
            "actuator.state_changed",
            {
                "device_id": _s(e.device_id),
                "state": e.state,
                "previous_state": e.previous_state,
                "location_id": _s(e.location_id),
                "zone_id": _s(e.zone_id),
            },
        )