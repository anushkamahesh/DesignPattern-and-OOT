import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.infrastructure.persistence.models import (
    ActuatorExecutionLogRow,
    ActuatorStateRow,
    DeviceRow,
)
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
        db.delete(leftover)  # state, execution and command rows cascade
        db.commit()


def send(device_id, command_type, payload=None):
    body = {"command_type": command_type, "device_id": str(device_id)}
    if payload is not None:
        body["payload"] = payload
    return client.post("/api/commands", json=body)


def history(device_id):
    rows = client.get("/api/commands?limit=200").json()
    return [r for r in rows if r["device_id"] == str(device_id)]


def state_row(db, device_id):
    db.expire_all()
    return db.get(ActuatorStateRow, uuid.UUID(device_id))


def execution_rows(db, device_id):
    db.expire_all()
    return db.scalars(
        select(ActuatorExecutionLogRow).where(ActuatorExecutionLogRow.device_id == uuid.UUID(device_id))
    ).all()


def age_state(db, device_id, minutes):
    row = db.get(ActuatorStateRow, uuid.UUID(device_id))
    row.updated_at = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    db.commit()


def test_start_pump_updates_state_and_writes_both_logs(actuator, db):
    r = send(actuator, "start_pump")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "success"
    assert body["command_type"] == "start_pump"
    assert body["device_id"] == actuator
    assert body["payload"] == {}
    assert body["error_message"] is None

    assert state_row(db, actuator).state == "running"
    rows = history(actuator)
    assert [h["status"] for h in rows] == ["success"]
    executions = execution_rows(db, actuator)
    assert len(executions) == 1 and executions[0].success is True
    assert executions[0].policy_applied == ["logging"]


def test_stop_pump_returns_to_idle(actuator, db):
    assert send(actuator, "start_pump").status_code == 200
    r = send(actuator, "stop_pump")
    assert r.status_code == 200 and r.json()["status"] == "success"
    assert state_row(db, actuator).state == "idle"


def test_illegal_state_is_rejected_with_409_and_changes_nothing(actuator, db):
    r = send(actuator, "stop_pump")  # an idle pump cannot be stopped
    assert r.status_code == 409
    body = r.json()
    assert body["status"] == "rejected"
    assert body["command_type"] == "stop_pump"
    assert body["device_id"] == actuator
    assert "idle" in body["error_message"]

    assert state_row(db, actuator) is None  # no state row was created or changed
    assert len(execution_rows(db, actuator)) == 0  # the port was never reached
    assert [h["status"] for h in history(actuator)] == ["rejected"]
    assert client.get(f"/api/actuators/{actuator}").json()["state"] == "idle"


def test_start_pump_while_running_is_rejected(actuator, db):
    assert send(actuator, "start_pump").status_code == 200
    r = send(actuator, "start_pump")
    assert r.status_code == 409 and r.json()["status"] == "rejected"
    assert state_row(db, actuator).state == "running"
    assert len(execution_rows(db, actuator)) == 1  # only the first start reached the port


def test_max_run_time_failure_is_logged_and_leaves_the_state(actuator, db):
    assert send(actuator, "start_pump").status_code == 200
    age_state(db, actuator, 31)

    r = send(actuator, "stop_pump")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "failed"
    assert body["error_message"] == "Max run time exceeded"

    assert state_row(db, actuator).state == "running"  # unchanged
    blocked = [e for e in execution_rows(db, actuator) if not e.success]
    assert len(blocked) == 1
    assert blocked[0].policy_applied == ["maxRunTime", "logging"]
    assert history(actuator)[0]["status"] == "failed"


def test_set_light_level_while_idle_turns_it_on(actuator, db):
    r = send(actuator, "set_light_level", {"level": 0.5})
    assert r.status_code == 200
    assert r.json()["status"] == "success"
    assert r.json()["payload"] == {"level": 0.5}
    assert state_row(db, actuator).state == "running"


def test_set_light_level_while_running_does_not_transition(actuator, db):
    assert send(actuator, "start_pump").status_code == 200
    before = state_row(db, actuator).updated_at
    r = send(actuator, "set_light_level", {"level": 1})
    assert r.status_code == 200 and r.json()["status"] == "success"
    after = state_row(db, actuator)
    assert after.state == "running"
    assert after.updated_at == before  # no transition, so the state clock is untouched


def test_set_light_level_in_a_state_that_forbids_it_is_rejected(actuator, db):
    assert go_state(actuator, "off").status_code == 200
    r = send(actuator, "set_light_level", {"level": 1})
    assert r.status_code == 409 and r.json()["status"] == "rejected"
    assert state_row(db, actuator).state == "off"


def go_state(device_id, target):
    return client.post(f"/api/devices/{device_id}/transition", json={"target": target})


@pytest.mark.parametrize("payload", [None, {}, {"level": "banana"}, {"level": 5}, {"level": -1}])
def test_invalid_light_level_is_400_and_writes_no_row(actuator, db, payload):
    before = len(history(actuator))
    r = send(actuator, "set_light_level", payload)
    assert r.status_code == 400
    assert len(history(actuator)) == before
    assert state_row(db, actuator) is None


def test_unknown_command_type_is_400_and_writes_no_row(actuator):
    r = send(actuator, "banana")
    assert r.status_code == 400
    assert history(actuator) == []


def test_missing_device_is_404_even_for_an_unknown_type():
    assert send(uuid.uuid4(), "start_pump").status_code == 404
    assert send(uuid.uuid4(), "banana").status_code == 404


def test_a_sensor_is_not_an_actuator(db):
    s = client.post("/api/sensors", json={"type": "moisture"}).json()
    try:
        assert send(s["id"], "start_pump").status_code == 404
        assert history(s["id"]) == []
    finally:
        row = db.get(DeviceRow, uuid.UUID(s["id"]))
        if row is not None:
            db.delete(row)
            db.commit()


def test_history_is_newest_first_and_respects_the_limit(actuator):
    send(actuator, "start_pump")
    send(actuator, "set_light_level", {"level": 0.3})
    send(actuator, "stop_pump")
    items = client.get("/api/commands?limit=2").json()
    assert len(items) == 2
    assert items[0]["created_at"] >= items[1]["created_at"]
    mine = history(actuator)
    assert [h["command_type"] for h in mine] == ["stop_pump", "set_light_level", "start_pump"]
    assert client.get("/api/commands?limit=0").status_code == 422
    assert client.get("/api/commands?limit=201").status_code == 422