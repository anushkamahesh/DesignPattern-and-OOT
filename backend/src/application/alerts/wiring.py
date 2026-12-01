from __future__ import annotations

from src.application.alerts.subscribers import (
    AlertPersistenceSubscriber,
    MoistureThresholdSubscriber,
)
from src.application.realtime.connection_manager import connection_manager
from src.application.realtime.ws_subscriber import WebSocketSubscriber
from src.domain.events.bus import EventBus
from src.infrastructure.persistence.alert_repository import AlertRepository
from src.infrastructure.persistence.zone_threshold_repository import ZoneThresholdRepository


def build_event_bus(session) -> EventBus:
    """Composition root for events: creates a bus for one unit of work (a request, a
    sampler tick, an MQTT message) and registers every subscriber on it. Publishers only
    ever see an EventBus. The dashboard WebSocket is one more subscriber here."""
    bus = EventBus()
    MoistureThresholdSubscriber(ZoneThresholdRepository(session).get_moisture_low).register(bus)
    AlertPersistenceSubscriber(AlertRepository(session)).register(bus)
    WebSocketSubscriber(connection_manager).register(bus)
    return bus