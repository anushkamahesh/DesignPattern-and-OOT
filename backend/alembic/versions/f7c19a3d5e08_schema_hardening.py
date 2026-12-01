"""schema_hardening

Revision ID: f7c19a3d5e08
Revises: e8b2c4d61f93
Create Date: 2026-11-29 12:00:00.000000

Forward-only: deferred indexes plus an idempotent demo seed. No earlier revision is edited.

Foreign key delete behaviour, as created by the earlier revisions:
  zones.location_id                   -> locations  CASCADE
  devices.zone_id, devices.location_id -> zones, locations  SET NULL (devices are kept)
  sensor_readings.device_id           -> devices    CASCADE
  automation_rules.location_id        -> locations  CASCADE
  actuator_states.device_id           -> devices    CASCADE
  actuator_execution_log.device_id    -> devices    CASCADE
  command_log.device_id               -> devices    CASCADE
  alerts.location_id, zone_id, device_id -> locations, zones, devices  SET NULL (alerts are kept)
sensor_readings (device_id, recorded_at) is already indexed by the sensor_readings revision.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f7c19a3d5e08'
down_revision: Union[str, Sequence[str], None] = 'e8b2c4d61f93'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# name, table, columns
INDEXES = [
    ("ix_alerts_status_created_at", "alerts", "status, created_at"),
    ("ix_alerts_device_id", "alerts", "device_id"),
    ("ix_devices_location_id", "devices", "location_id"),
    ("ix_command_log_device_id_created_at", "command_log", "device_id, created_at"),
    ("ix_actuator_execution_log_device_id_created_at", "actuator_execution_log", "device_id, created_at"),
]

# Fixed ids make the seed idempotent: running it again inserts nothing.
LOCATION = "00000000-0000-4000-8000-0000000000a1"
ZONE = "00000000-0000-4000-8000-0000000000a2"
SENSOR = "00000000-0000-4000-8000-0000000000a3"
PUMP = "00000000-0000-4000-8000-0000000000a4"
READING = "00000000-0000-4000-8000-0000000000a5"

SEED = [
    f"INSERT INTO locations (id, name) VALUES ('{LOCATION}', 'Demo Location') ON CONFLICT (id) DO NOTHING",
    f"INSERT INTO zones (id, location_id, name, moisture_threshold_low, moisture_threshold_high) "
    f"VALUES ('{ZONE}', '{LOCATION}', 'Bench 1', 0.2000, 0.6000) ON CONFLICT (id) DO NOTHING",
    # A simulation sensor on a 5 second interval with tracking on, assigned to Bench 1, so the
    # dashboard moves with no hardware and no broker.
    f"INSERT INTO devices (id, device_type, role, display_name, default_config, device_family, "
    f"zone_id, location_id, sampling_interval_seconds, tracking_enabled) VALUES "
    f"('{SENSOR}', 'moisture', 'sensor', 'Demo moisture sensor', "
    f"'{{\"protocol\": \"simulation\", \"sampling_interval_seconds\": 5}}'::jsonb, 'simulation', "
    f"'{ZONE}', '{LOCATION}', 5, true) ON CONFLICT (id) DO NOTHING",
    f"INSERT INTO devices (id, device_type, role, display_name, default_config, device_family) "
    f"VALUES ('{PUMP}', 'pump', 'actuator', 'Demo pump', '{{}}'::jsonb, 'simulation') "
    f"ON CONFLICT (id) DO NOTHING",
    f"INSERT INTO actuator_states (device_id, state) VALUES ('{PUMP}', 'idle') "
    f"ON CONFLICT (device_id) DO NOTHING",
    f"INSERT INTO sensor_readings (id, device_id, value, unit, source) "
    f"VALUES ('{READING}', '{SENSOR}', 0.3500, 'vwc', 'simulation') ON CONFLICT (id) DO NOTHING",
]


def upgrade() -> None:
    """Upgrade schema."""
    for name, table, columns in INDEXES:
        op.execute(sa.text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({columns})"))
    for statement in SEED:
        op.execute(sa.text(statement))


def downgrade() -> None:
    """Downgrade schema."""
    # devices first (readings, states and logs cascade), then the location (zones cascade)
    op.execute(sa.text(f"DELETE FROM devices WHERE id IN ('{SENSOR}', '{PUMP}')"))
    op.execute(sa.text(f"DELETE FROM locations WHERE id = '{LOCATION}'"))
    for name, _table, _columns in INDEXES:
        op.execute(sa.text(f"DROP INDEX IF EXISTS {name}"))