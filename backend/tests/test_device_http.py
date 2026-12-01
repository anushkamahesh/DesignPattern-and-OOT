import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from src.application.readings.sampler import SimulationSampler
from src.application.readings.service import ReadingIngest
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from src.infrastructure.persistence.models import DeviceRow
from src.infrastructure.persistence.session import get_db
from src.main import app

client = TestClient(app)


@pytest.fixture
def db():
    session = next(get_db())
    yield session
    session.close()


@pytest.fixture
def sensors(db):
    ids = []
    yield ids
    db.expire_all()
    for device_id in ids:
        row = db.get(DeviceRow, uuid.UUID(device_id))
        if row is not None:
            db.delete(row)
    db.commit()


def new_sensor(sensors):
    r = client.post("/api/sensors", json={"type": "moisture"})
    assert r.status_code == 201, r.text
    sensors.append(r.json()["id"])
    return r.json()["id"]


def test_get_sampling_returns_the_device_columns(sensors):
    sensor = new_sensor(sensors)
    assert client.get(f"/api/devices/{sensor}/sampling").json() == {
        "sampling_interval_seconds": 300,
        "tracking_enabled": True,
    }
    client.patch(f"/api/devices/{sensor}/sampling", json={"sampling_interval_seconds": 60, "tracking_enabled": False})
    assert client.get(f"/api/devices/{sensor}/sampling").json() == {
        "sampling_interval_seconds": 60,
        "tracking_enabled": False,
    }


def test_post_reading_stores_a_row_with_source_http(sensors):
    sensor = new_sensor(sensors)
    r = client.post(f"/api/devices/{sensor}/readings", json={"value": 0.41, "unit": "vwc"})
    assert r.status_code == 201
    body = r.json()
    assert body["device_id"] == sensor and body["source"] == "http"
    assert body["value"] == pytest.approx(0.41) and body["unit"] == "vwc"
    stored = client.get(f"/api/sensors/{sensor}/readings?limit=5").json()
    assert stored[0]["source"] == "http" and stored[0]["value"] == pytest.approx(0.41)


def test_post_reading_with_tracking_off_still_stores_the_row(sensors):
    sensor = new_sensor(sensors)
    client.patch(f"/api/devices/{sensor}/sampling", json={"sampling_interval_seconds": 60, "tracking_enabled": False})
    assert client.post(f"/api/devices/{sensor}/readings", json={"value": 0.3, "unit": "vwc"}).status_code == 201
    assert len(client.get(f"/api/sensors/{sensor}/readings?limit=5").json()) == 1


def test_an_unknown_device_is_404_for_get_and_post():
    missing = uuid.uuid4()
    assert client.get(f"/api/devices/{missing}/sampling").status_code == 404
    assert client.post(f"/api/devices/{missing}/readings", json={"value": 0.4, "unit": "vwc"}).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"unit": "vwc"},
        {"value": "abc", "unit": "vwc"},
        {"value": 0.4},
        {"value": 0.4, "unit": ""},
        {"value": 0.4, "unit": "x" * 33},
        {"value": 1e9, "unit": "vwc"},
    ],
)
def test_invalid_reading_bodies_are_422(sensors, body):
    sensor = new_sensor(sensors)
    assert client.post(f"/api/devices/{sensor}/readings", json=body).status_code == 422
    assert client.get(f"/api/sensors/{sensor}/readings?limit=5").json() == []


def test_sampling_patch_for_an_http_device_only_updates_the_columns(sensors, db):
    sensor = new_sensor(sensors)
    row = db.get(DeviceRow, uuid.UUID(sensor))
    row.default_config = {**(row.default_config or {}), "protocol": "http"}
    db.commit()
    r = client.patch(f"/api/devices/{sensor}/sampling", json={"sampling_interval_seconds": 30, "tracking_enabled": True})
    assert r.status_code == 200
    assert client.get(f"/api/devices/{sensor}/sampling").json() == {
        "sampling_interval_seconds": 30,
        "tracking_enabled": True,
    }


def test_the_translator_source_defaults_to_mqtt_and_can_be_http():
    device, now = uuid.uuid4(), datetime.now(timezone.utc)
    assert MqttSensorAdapter.translate(device, {"value": 0.4, "unit": "vwc"}, now).source == "mqtt"
    assert MqttSensorAdapter.translate(device, {"value": 0.4, "unit": "vwc"}, now, source="http").source == "http"


class OneDeviceRepo:
    def __init__(self, protocol):
        self.device = SimpleNamespace(
            id=uuid.uuid4(),
            device_type="moisture",
            default_config={"protocol": protocol},
            tracking_enabled=True,
            sampling_interval_seconds=5,
            location_id=None,
            zone_id=None,
        )
        self.inserted = []

    def list_simulation_tracked_devices(self):
        return [self.device]

    def get_latest(self, device_id):
        return None

    def get_device(self, device_id):
        return self.device

    def insert(self, reading):
        self.inserted.append(reading)
        return SimpleNamespace(
            device_id=reading.device_id, value=reading.value, unit=reading.unit,
            source=reading.source, recorded_at=reading.recorded_at,
        )


@pytest.mark.parametrize("protocol,expected", [("simulation", 1), ("http", 0), ("mqtt", 0)])
def test_the_sampler_only_samples_simulation_devices(protocol, expected):
    repo = OneDeviceRepo(protocol)
    recorded = SimulationSampler(repo, ReadingIngest(repo)).run_once(datetime.now(timezone.utc))
    assert recorded == expected and len(repo.inserted) == expected