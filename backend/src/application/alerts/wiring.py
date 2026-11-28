from __future__ import annotations

from src.application.alerts.subscribers import (
    AlertPersistenceSubscriber,
    MoistureThresholdSubscriber,
)
from src.domain.events.bus import EventBus
from src.infrastructure.persistence.alert_repository import AlertRepository
from src.infrastructure.persistence.zone_threshold_repository import ZoneThresholdRepository


def build_event_bus(session) -> EventBus:
    """Composition root for events: creates a bus for one unit of work (a request or
    a sampler tick) and registers the subscribers on it. Publishers only ever see an
    EventBus, never the subscribers or the alert repository."""
    bus = EventBus()
    MoistureThresholdSubscriber(ZoneThresholdRepository(session).get_moisture_low).register(bus)
    AlertPersistenceSubscriber(AlertRepository(session)).register(bus)
    return bus