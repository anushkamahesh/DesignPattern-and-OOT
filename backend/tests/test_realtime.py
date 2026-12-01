import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from src.application.alerts.subscribers import AlertPersistenceSubscriber
from src.application.realtime.connection_manager import ConnectionManager
from src.application.realtime.ws_subscriber import WebSocketSubscriber
from src.domain.events.bus import EventBus
from src.domain.events.events import (
    ActuatorStateChanged,
    AlertCreated,
    ReadingCreated,
    ThresholdCrossed,
)
from src.infrastructure.persistence.models import AlertRow, DeviceRow
from src.infrastructure.persistence.session import get_db
from src.main import app

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


# ---- the WebSocket subscriber maps bus events to frames ----
class FakeManager:
    def __init__(self):
        self.messages = []

    def broadcast(self, message):
        self.messages.append(message)


def ws_bus():
    manager, bus = FakeManager(), EventBus()
    WebSocketSubscriber(manager).register(bus)
    return bus, manager


def test_reading_created_is_forwarded_with_its_zone():
    bus, manager = ws_bus()
    device, location, zone = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    bus.publish(ReadingCreated(device, 0.31, "vwc", "simulation", NOW, location, zone))
    assert manager.messages == [
        {
            "type": "reading.created",
            "payload": {
                "device_id": str(device),
                "value": 0.31,
                "unit": "vwc",
                "source": "simulation",
                "recorded_at": NOW.isoformat(),
                "location_id": str(location),
                "zone_id": str(zone),
            },
        }
    ]


def test_an_unassigned_device_has_null_location_and_zone():
    bus, manager = ws_bus()
    bus.publish(ReadingCreated(uuid.uuid4(), 0.31, "vwc", "http", NOW))
    payload = manager.messages[0]["payload"]
    assert payload["location_id"] is None and payload["zone_id"] is None and payload["source"] == "http"


def test_alert_created_is_forwarded():
    bus, manager = ws_bus()
    alert, device, zone = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    bus.publish(AlertCreated(alert, "threshold.crossed", "warning", "Moisture below zone low", "active", NOW, device, None, zone))
    assert manager.messages == [
        {
            "type": "alert.created",
            "payload": {
                "id": str(alert),
                "event_type": "threshold.crossed",
                "severity": "warning",
                "message": "Moisture below zone low",
                "status": "active",
                "created_at": NOW.isoformat(),
                "device_id": str(device),
                "location_id": None,
                "zone_id": str(zone),
            },
        }
    ]


def test_actuator_state_change_is_forwarded():
    bus, manager = ws_bus()
    device = uuid.uuid4()
    bus.publish(ActuatorStateChanged(state="running", previous_state="idle", device_id=device))
    assert manager.messages == [
        {
            "type": "actuator.state_changed",
            "payload": {
                "device_id": str(device),
                "state": "running",
                "previous_state": "idle",
                "location_id": None,
                "zone_id": None,
            },
        }
    ]


def test_events_the_dashboard_does_not_follow_are_not_forwarded():
    bus, manager = ws_bus()
    bus.publish(ThresholdCrossed(moisture=0.1, threshold_low=0.2))
    assert manager.messages == []


# ---- AlertCreated is published after each stored alert ----
class FakeAlertRepo:
    def insert(self, **fields):
        return SimpleNamespace(id=uuid.uuid4(), status="active", created_at=NOW, **fields)


def test_each_stored_alert_is_announced_as_alert_created():
    bus, seen = EventBus(), []
    AlertPersistenceSubscriber(FakeAlertRepo()).register(bus)
    bus.subscribe(AlertCreated, seen.append)
    device, zone = uuid.uuid4(), uuid.uuid4()
    bus.publish(ThresholdCrossed(moisture=0.1, threshold_low=0.2, device_id=device, zone_id=zone))
    bus.publish(ActuatorStateChanged(state="idle", previous_state="running", device_id=device))  # not an alert
    bus.publish(ActuatorStateChanged(state="error", previous_state="running", device_id=device))
    assert [(a.event_type, a.severity) for a in seen] == [
        ("threshold.crossed", "warning"),
        ("state.changed", "critical"),
    ]
    assert seen[0].zone_id == zone and seen[0].device_id == device


# ---- the connection manager ----
class FakeSocket:
    def __init__(self, fail=False):
        self.accepted, self.sent, self.fail = False, [], fail

    async def accept(self):
        self.accepted = True

    async def send_json(self, data):
        if self.fail:
            raise RuntimeError("closed")
        self.sent.append(data)


def test_broadcast_reaches_every_connected_client():
    message = {"type": "x", "payload": {}}

    async def scenario():
        manager, a, b = ConnectionManager(), FakeSocket(), FakeSocket()
        await manager.connect(a)
        await manager.connect(b)
        manager.broadcast(message)
        await asyncio.sleep(0.05)
        return manager, a, b

    manager, a, b = asyncio.run(scenario())
    assert a.accepted and b.accepted
    assert a.sent == [message] and b.sent == [message]
    assert manager.client_count == 2


def test_broadcast_from_a_worker_thread_is_delivered():
    message = {"type": "x", "payload": {"n": 1}}

    async def scenario():
        manager, a = ConnectionManager(), FakeSocket()
        await manager.connect(a)
        await asyncio.to_thread(manager.broadcast, message)  # publishers run in worker threads
        await asyncio.sleep(0.05)
        return a

    assert asyncio.run(scenario()).sent == [message]


def test_a_client_that_fails_is_dropped_and_the_others_still_receive():
    message = {"type": "x", "payload": {}}

    async def scenario():
        manager, bad, good = ConnectionManager(), FakeSocket(fail=True), FakeSocket()
        await manager.connect(bad)
        await manager.connect(good)
        manager.broadcast(message)
        await asyncio.sleep(0.05)
        return manager, good

    manager, good = asyncio.run(scenario())
    assert good.sent == [message]
    assert manager.client_count == 1


def test_disconnect_removes_the_client():
    async def scenario():
        manager, a = ConnectionManager(), FakeSocket()
        await manager.connect(a)
        manager.disconnect(a)
        return manager

    assert asyncio.run(scenario()).client_count == 0


def test_broadcast_with_no_loop_or_no_clients_does_nothing():
    ConnectionManager().broadcast({"type": "x", "payload": {}})


# ---- end to end over the dashboard socket ----
client = TestClient(app)


@pytest.fixture
def db():
    session = next(get_db())
    yield session
    session.close()


@pytest.fixture
def created(db):
    tracker = {"locations": [], "devices": []}
    yield tracker
    db.expire_all()
    ids = [uuid.UUID(d) for d in tracker["devices"]]
    if ids:
        db.execute(delete(AlertRow).where(AlertRow.device_id.in_(ids)))
        db.commit()
    for lid in tracker["locations"]:
        client.delete(f"/api/locations/{lid}")
    for did in tracker["devices"]:
        row = db.get(DeviceRow, uuid.UUID(did))
        if row is not None:
            db.delete(row)
    db.commit()


def make_zone(created, low=0.2, high=0.6):
    r = client.post(
        "/api/locations/config",
        json={
            "location_name": f"Live-{uuid.uuid4().hex[:8]}",
            "zones": [{"name": "Bench 1", "moisture_threshold_low": low, "moisture_threshold_high": high}],
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    created["locations"].append(body["location"]["id"])
    return body["location"]["id"], body["zones"][0]["id"]


def make_sensor(created, zone_id, tracking=True):
    r = client.post("/api/sensors", json={"type": "moisture"})
    assert r.status_code == 201, r.text
    device_id = r.json()["id"]
    created["devices"].append(device_id)
    client.patch(
        f"/api/devices/{device_id}/sampling",
        json={"sampling_interval_seconds": 3600, "tracking_enabled": tracking},
    )
    assert client.patch(f"/api/devices/{device_id}/zone", json={"zone_id": zone_id}).status_code == 200
    return device_id


def make_pump(created, db):
    row = DeviceRow(device_type="pump", role="actuator", display_name=f"Pump-{uuid.uuid4().hex[:6]}", default_config={})
    db.add(row)
    db.commit()
    db.refresh(row)
    created["devices"].append(str(row.id))
    return str(row.id)


def receive(ws, timeout=5.0):
    """receive_json blocks, so wait for it in a thread and give up after the timeout."""
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(ws.receive_json)
    try:
        return future.result(timeout=timeout)
    finally:
        pool.shutdown(wait=False)


def frames_until(ws, wanted, limit=10):
    seen = {}
    for _ in range(limit):
        frame = receive(ws)
        seen.setdefault(frame["type"], frame)
        if wanted <= set(seen):
            break
    return seen


def test_a_tracked_read_pushes_reading_and_alert_frames_with_the_zone(created):
    # simulated values are 0.2 to 0.6, so a zone with low 0.9 is always crossed
    lid, zone = make_zone(created, low=0.9, high=1.0)
    sensor = make_sensor(created, zone)
    with client.websocket_connect("/api/ws") as ws:
        assert client.post(f"/api/sensors/{sensor}/read").status_code == 201
        seen = frames_until(ws, {"reading.created", "alert.created"})
    reading = seen["reading.created"]["payload"]
    assert reading["device_id"] == sensor and reading["zone_id"] == zone and reading["location_id"] == lid
    assert reading["source"] == "simulation" and reading["unit"] == "vwc"
    alert = seen["alert.created"]["payload"]
    assert alert["device_id"] == sensor and alert["zone_id"] == zone
    assert alert["event_type"] == "threshold.crossed" and alert["severity"] == "warning"


def test_tracking_off_stores_the_row_but_pushes_no_reading_frame(created, db):
    _, zone = make_zone(created)
    sensor = make_sensor(created, zone, tracking=False)
    pump = make_pump(created, db)
    with client.websocket_connect("/api/ws") as ws:
        assert client.post(f"/api/sensors/{sensor}/read").status_code == 201
        assert client.post(f"/api/devices/{pump}/transition", json={"target": "running"}).status_code == 200
        first = receive(ws)
    # frames arrive in order, so the first one being the pump proves no reading frame came before it
    assert first["type"] == "actuator.state_changed"
    assert first["payload"]["device_id"] == pump and first["payload"]["state"] == "running"
    assert len(client.get(f"/api/sensors/{sensor}/readings?limit=5").json()) == 1


def test_a_device_http_reading_is_pushed_with_source_http(created):
    _, zone = make_zone(created)
    sensor = make_sensor(created, zone)
    with client.websocket_connect("/api/ws") as ws:
        r = client.post(f"/api/devices/{sensor}/readings", json={"value": 0.41, "unit": "vwc"})
        assert r.status_code == 201
        frame = frames_until(ws, {"reading.created"})["reading.created"]
    assert frame["payload"]["device_id"] == sensor
    assert frame["payload"]["source"] == "http" and frame["payload"]["value"] == pytest.approx(0.41)
    assert frame["payload"]["zone_id"] == zone