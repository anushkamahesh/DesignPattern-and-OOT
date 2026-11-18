import uuid

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.persistence.models import ActuatorStateRow, DeviceRow
from src.infrastructure.persistence.session import get_db
from src.main import app

client = TestClient(app)


@pytest.fixture
def db():
    session = next(get_db())
    yield session
    session.close()


@pytest.fixture
def actuator(db):
    row = DeviceRow(
        device_type="pump",
        role="actuator",
        display_name=f"Pump-{uuid.uuid4().hex[:6]}",
        default_config={},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    device_id = str(row.id)
    yield device_id
    db.expire_all()
    leftover = db.get(DeviceRow, uuid.UUID(device_id))
    if leftover is not None:
        db.delete(leftover)  # the actuator_states row cascades
        db.commit()


def stored_state(db, device_id):
    db.expire_all()
    row = db.get(ActuatorStateRow, uuid.UUID(device_id))
    return row.state if row else None


def go(device_id, target):
    return client.post(f"/api/devices/{device_id}/transition", json={"target": target})


def test_list_includes_state_and_allowed_commands(actuator):
    items = client.get("/api/actuators").json()
    mine = next(a for a in items if a["id"] == actuator)
    assert mine["role"] == "actuator"
    assert mine["state"] == "idle"
    assert "start_pump" in mine["allowed_commands"]
    assert "running" in mine["allowed_targets"]
    one = client.get(f"/api/actuators/{actuator}").json()
    assert one["state"] == "idle"


def test_missing_actuator_is_404():
    missing = uuid.uuid4()
    assert client.get(f"/api/actuators/{missing}").status_code == 404
    assert go(missing, "running").status_code == 404


def test_a_sensor_is_not_an_actuator(db):
    s = client.post("/api/sensors", json={"type": "moisture"}).json()
    try:
        assert client.get(f"/api/actuators/{s['id']}").status_code == 404
        assert go(s["id"], "running").status_code == 404
        assert s["id"] not in [a["id"] for a in client.get("/api/actuators").json()]
    finally:
        row = db.get(DeviceRow, uuid.UUID(s["id"]))
        if row is not None:
            db.delete(row)
            db.commit()


def test_legal_transition_updates_the_database(actuator, db):
    assert stored_state(db, actuator) is None  # no row yet: reads as idle
    r = go(actuator, "running")
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "running"
    assert set(body["allowed_commands"]) == {"stop_pump", "report_fault", "set_light_level"}
    assert stored_state(db, actuator) == "running"
    # a fresh request reads the persisted state
    assert client.get(f"/api/actuators/{actuator}").json()["state"] == "running"


def test_illegal_transition_is_409_and_state_is_unchanged(actuator, db):
    assert go(actuator, "running").status_code == 200
    r = go(actuator, "off")  # running -> off is not allowed
    assert r.status_code == 409
    assert "running" in r.json()["detail"]
    assert stored_state(db, actuator) == "running"


def test_rejected_transition_does_not_create_a_row(actuator, db):
    r = go(actuator, "idle")  # idle -> idle is not a legal edge
    assert r.status_code == 409
    assert stored_state(db, actuator) is None
    assert client.get(f"/api/actuators/{actuator}").json()["state"] == "idle"


def test_unknown_target_is_400_and_state_is_unchanged(actuator, db):
    assert go(actuator, "running").status_code == 200
    r = go(actuator, "banana")
    assert r.status_code == 400
    assert stored_state(db, actuator) == "running"


def test_full_lifecycle(actuator, db):
    for target in ["running", "idle", "maintenance", "idle", "error", "idle", "off", "idle"]:
        r = go(actuator, target)
        assert r.status_code == 200, (target, r.text)
        assert stored_state(db, actuator) == target