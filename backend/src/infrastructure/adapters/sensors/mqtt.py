from __future__ import annotations

from datetime import datetime
from uuid import UUID

from src.domain.sensors.reading import Reading

# Translates an inbound dict, e.g. {"value": 0.41, "unit": "vwc"}, into Reading. The device
# HTTP route and the MQTT subscriber both call this, so there is one translator. It opens
# no connection: the transports live elsewhere. source defaults to "mqtt"; the HTTP route
# passes "http".


class MqttSensorAdapter:
    @staticmethod
    def translate(device_id: UUID, payload: dict, now: datetime, source: str = "mqtt") -> Reading:
        return Reading(
            device_id=device_id,
            value=float(payload["value"]),
            unit=str(payload.get("unit", "")),
            source=source,
            recorded_at=now,
        )