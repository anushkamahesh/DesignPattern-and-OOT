# Schema and migration chain

`alembic upgrade head` on an empty Postgres creates the whole schema. Revisions are
forward-only: an applied revision is never edited.

| Revision | Message | What it adds |
|---|---|---|
| 8c967ffd58b9 | baseline | empty starting point |
| 89ae7983ccdb | devices | devices table |
| a7f038945a2f | devices | devices adjustments |
| ef0f25628c14 | device_family | devices.device_family |
| efaf95186a8d | locations_and_zones | locations, zones, devices.zone_id and location_id |
| 2357a17d9c63 | sensor_readings | sensor_readings, sampling columns on devices |
| 5217c3a1ab62 | automation_rules | automation_rules |
| 7d2f9b3c41ae | actuator_states | actuator_states, seeded to idle |
| c41e7a92d0b5 | actuator_execution_log | actuator_execution_log |
| d5a83f1e7c26 | command_log | command_log |
| e8b2c4d61f93 | alerts | alerts |
| f7c19a3d5e08 | schema_hardening | deferred indexes and an idempotent demo seed |

## Foreign keys and what happens on delete

| Column | References | On delete |
|---|---|---|
| zones.location_id | locations | CASCADE |
| devices.zone_id | zones | SET NULL (the device stays, unassigned) |
| devices.location_id | locations | SET NULL |
| sensor_readings.device_id | devices | CASCADE |
| automation_rules.location_id | locations | CASCADE |
| actuator_states.device_id | devices | CASCADE |
| actuator_execution_log.device_id | devices | CASCADE |
| command_log.device_id | devices | CASCADE |
| alerts.location_id, zone_id, device_id | locations, zones, devices | SET NULL (the alert stays, scope cleared) |

## Indexes added by schema_hardening

`alerts (status, created_at)`, `alerts (device_id)`, `devices (location_id)`,
`command_log (device_id, created_at)` and `actuator_execution_log (device_id, created_at)`.
`sensor_readings (device_id, recorded_at)` already existed, and serves "latest reading".

## Demo seed

Fixed ids and `ON CONFLICT DO NOTHING`, so it is idempotent: a location "Demo Location" with
zone "Bench 1" (low 0.20, high 0.60), a simulation moisture sensor on a 5 second interval with
tracking on, assigned to that zone, an unassigned "Demo pump" (idle), and one reading. The
zone's low threshold is 0.20 and simulated values run from 0.2 to 0.6, so the seed raises no
alerts.