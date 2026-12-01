from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Callable, Optional
from urllib.parse import urlparse
from uuid import UUID

from src.application.readings.service import DeviceNotFoundError
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter

logger = logging.getLogger(__name__)

READING_TOPIC_FILTER = "greenhouse/devices/+/reading"


def config_topic(device_id: UUID) -> str:
    return f"greenhouse/devices/{device_id}/config"


class MqttBroker:
    """Optional MQTT link. It does nothing unless MQTT_BROKER_URL is set. A reading on
    greenhouse/devices/{device_id}/reading goes through the Phase 5 translator and then
    ReadingIngest, which stores it and publishes reading.created. This class parses the
    topic and the JSON text only; it never builds a Reading itself or publishes events.
    For protocol=mqtt devices it also publishes the retained sampling config."""

    def __init__(self, url: Optional[str] = None, ingest_scope: Optional[Callable] = None) -> None:
        self._url_override = url
        self._scope = ingest_scope
        self._client = None

    @property
    def url(self) -> str:
        raw = self._url_override if self._url_override is not None else os.getenv("MQTT_BROKER_URL", "")
        return (raw or "").strip()

    @property
    def configured(self) -> bool:
        return bool(self.url)

    @property
    def running(self) -> bool:
        return self._client is not None

    def configure(self, ingest_scope: Callable) -> None:
        """ingest_scope() is a context manager that yields a ReadingIngest wired with the bus."""
        self._scope = ingest_scope

    def start(self) -> bool:
        if not self.configured:
            return False
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            logger.warning("MQTT_BROKER_URL is set but paho-mqtt is not installed; MQTT is off")
            return False
        parsed = urlparse(self.url if "://" in self.url else f"mqtt://{self.url}")
        host, port = parsed.hostname or "localhost", parsed.port or 1883
        try:
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="greenhouse-backend")
        except AttributeError:  # paho-mqtt 1.x
            client = mqtt.Client(client_id="greenhouse-backend")
        client.on_connect = self._on_connect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.connect_async(host, port)
        client.loop_start()
        self._client = client
        logger.info("MQTT subscriber started for %s:%s", host, port)
        return True

    def stop(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            client.loop_stop()
            client.disconnect()

    def _on_connect(self, client, userdata, flags, reason_code=None, properties=None) -> None:
        client.subscribe(READING_TOPIC_FILTER, qos=1)

    def _on_message(self, client, userdata, msg) -> None:
        self.handle_message(msg.topic, msg.payload)

    def handle_message(self, topic: str, payload: bytes) -> bool:
        """Returns True when a reading was stored; anything else is logged and dropped."""
        parts = topic.split("/")
        if len(parts) != 4 or parts[0] != "greenhouse" or parts[1] != "devices" or parts[3] != "reading":
            logger.warning("dropping a message on unexpected topic %s", topic)
            return False
        try:
            device_id = UUID(parts[2])
        except ValueError:
            logger.warning("dropping a message for a non-UUID device id on %s", topic)
            return False
        try:
            data = json.loads(payload)
        except (ValueError, TypeError):
            logger.warning("dropping a non-JSON payload on %s", topic)
            return False
        if not isinstance(data, dict):
            logger.warning("dropping a payload that is not an object on %s", topic)
            return False
        if self._scope is None:
            logger.warning("no ingest configured; dropping a message on %s", topic)
            return False
        try:
            with self._scope() as ingest:
                reading = MqttSensorAdapter.translate(
                    device_id, data, datetime.now(timezone.utc), source="mqtt"
                )
                ingest.record_translated(reading)
        except DeviceNotFoundError:
            logger.warning("dropping a reading for unknown device %s", device_id)
            return False
        except Exception:
            logger.exception("dropping an invalid reading on %s", topic)
            return False
        return True

    def publish_config(self, device_id: UUID, interval_seconds: int, tracking_enabled: bool) -> bool:
        """Retained message the controller follows. Only when the broker link is running."""
        client = self._client
        if client is None:
            return False
        body = json.dumps(
            {"sampling_interval_seconds": interval_seconds, "tracking_enabled": tracking_enabled}
        )
        client.publish(config_topic(device_id), body, qos=1, retain=True)
        return True


# One broker link for the process: main starts it, the sampling route publishes through it.
broker = MqttBroker()