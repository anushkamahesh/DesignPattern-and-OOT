import uuid

import pytest
from sqlalchemy import text

from src.infrastructure.persistence.models import ActuatorStateRow, DeviceRow
from src.infrastructure.persistence.session import get_db

SEED_SENSOR = "00000000-0000-4000-8000-0000000000a3"
SEED_PUMP = "00000000-0000-4000-8000-0000000000a4"


@pytest.fixture
def db():
    session = next(get_db())
    yield session
    session.close()


def test_the_hardening_indexes_exist(db):
    names = {r[0] for r in db.execute(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"))}
    assert {
        "ix_alerts_status_created_at",
        "ix_alerts_device_id",
        "ix_devices_location_id",
        "ix_command_log_device_id_created_at",
        "ix_actuator_execution_log_device_id_created_at",
        "ix_sensor_readings_device_id_recorded_at",
    } <= names


def test_the_seed_sensor_is_a_tracked_5_second_simulation_sensor_in_a_zone(db):
    sensor = db.get(DeviceRow, uuid.UUID(SEED_SENSOR))
    assert sensor is not None
    assert sensor.role == "sensor" and sensor.device_family == "simulation"
    assert sensor.default_config["protocol"] == "simulation"
    assert sensor.sampling_interval_seconds == 5 and sensor.tracking_enabled is True
    assert sensor.zone_id is not None and sensor.location_id is not None


def test_the_seed_pump_is_an_unassigned_idle_actuator(db):
    pump = db.get(DeviceRow, uuid.UUID(SEED_PUMP))
    assert pump is not None and pump.role == "actuator"
    assert pump.zone_id is None and pump.location_id is None
    state = db.get(ActuatorStateRow, uuid.UUID(SEED_PUMP))
    assert state is not None and state.state == "idle"