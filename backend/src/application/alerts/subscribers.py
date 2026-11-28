from __future__ import annotations

from typing import Callable, Optional
from uuid import UUID

from src.domain.events.bus import EventBus
from src.domain.events.events import (
    ActuatorStateChanged,
    CommandFailed,
    ReadingCreated,
    ThresholdCrossed,
)

MOISTURE_UNIT = "vwc"
THRESHOLD_MESSAGE = "Moisture below zone low"
ERROR_STATE = "error"
ERROR_MESSAGE = "Actuator entered error"

# zone_id -> that zone's moisture_threshold_low, or None when the zone no longer exists
ZoneLowLookup = Callable[[UUID], Optional[float]]


class MoistureThresholdSubscriber:
    """Listens for ReadingCreated and publishes ThresholdCrossed when a moisture
    reading is strictly below its zone's low threshold. A reading with no zone, or
    in another unit, publishes nothing."""

    def __init__(self, zone_low_lookup: ZoneLowLookup) -> None:
        self._lookup = zone_low_lookup
        self._bus: Optional[EventBus] = None

    def register(self, bus: EventBus) -> None:
        self._bus = bus
        bus.subscribe(ReadingCreated, self.on_reading_created)

    def on_reading_created(self, event: ReadingCreated) -> None:
        if event.unit != MOISTURE_UNIT or event.zone_id is None:
            return
        low = self._lookup(event.zone_id)
        if low is None or event.value >= low:
            return
        self._bus.publish(
            ThresholdCrossed(
                moisture=event.value,
                threshold_low=low,
                device_id=event.device_id,
                location_id=event.location_id,
                zone_id=event.zone_id,
            )
        )


class AlertPersistenceSubscriber:
    """Turns events into alert rows. It is the only place that knows which events
    become alerts, and with what severity and message."""

    def __init__(self, repo) -> None:
        self._repo = repo

    def register(self, bus: EventBus) -> None:
        bus.subscribe(ThresholdCrossed, self.on_threshold_crossed)
        bus.subscribe(CommandFailed, self.on_command_failed)
        bus.subscribe(ActuatorStateChanged, self.on_state_changed)

    def on_threshold_crossed(self, event: ThresholdCrossed) -> None:
        self._repo.insert(
            event_type=ThresholdCrossed.name,
            severity="warning",
            message=THRESHOLD_MESSAGE,
            device_id=event.device_id,
            location_id=event.location_id,
            zone_id=event.zone_id,
        )

    def on_command_failed(self, event: CommandFailed) -> None:
        self._repo.insert(
            event_type=CommandFailed.name,
            severity="warning",
            message=event.message,
            device_id=event.device_id,
            location_id=event.location_id,
            zone_id=event.zone_id,
        )

    def on_state_changed(self, event: ActuatorStateChanged) -> None:
        if event.state != ERROR_STATE:
            return
        self._repo.insert(
            event_type=ActuatorStateChanged.name,
            severity="critical",
            message=ERROR_MESSAGE,
            device_id=event.device_id,
            location_id=event.location_id,
            zone_id=event.zone_id,
        )