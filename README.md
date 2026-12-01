# Smart Greenhouse

## Live updates (Phase 12)

The dashboard follows the event bus over a WebSocket, so values change without a refresh.

1. Start the stack: `docker compose up -d`. Migrate and seed an empty database with
   `docker compose exec backend alembic upgrade head`. No broker and no hardware are needed.
2. Open http://localhost:5173. The header shows **Live: Connected**. The seeded
   "Demo moisture sensor" is a simulation sensor on a 5 second interval with tracking on, so its
   value and time change every few seconds with no "Read now". While the socket is connected the
   card shows "live" and does not poll. Stop the backend and the badge shows "Down (polling)"
   and the cards poll every 5 seconds again. Start it and the socket reconnects (1 to 10 s).
3. API reference: http://localhost:8000/scalar (OpenAPI at `/openapi.json`).

**Dashboard WebSocket:** `ws://localhost:8000/api/ws` (`wss://` behind TLS). The base URL comes
from `VITE_API_BASE_URL`. It is receive-only for the browser and is not a device channel.
Frames are `{"type": ..., "payload": ...}`:

| type | payload |
|---|---|
| `reading.created` | device_id, value, unit, source, recorded_at, location_id, zone_id |
| `actuator.state_changed` | device_id, state, previous_state, location_id, zone_id |
| `alert.created` | id, event_type, severity, message, status, created_at, device_id, location_id, zone_id |

Ids are UUID strings, and `location_id` and `zone_id` are null for an unassigned device. A device
with tracking off stores readings but sends no `reading.created` frame. The server needs a
WebSocket library: `websockets` must be installed next to uvicorn.

**Device HTTP** (for a controller with `protocol: http`; the course demo does not need it):

```powershell
$id = "00000000-0000-4000-8000-0000000000a3"   # or any sensor id
Invoke-RestMethod http://localhost:8000/api/devices/$id/sampling
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/devices/$id/readings -ContentType "application/json" -Body '{"value":0.41,"unit":"vwc"}'
```

The reading is stored with source `http` and, with tracking on, pushed as `reading.created`. The
controller applies the interval itself: the backend never polls it and never pushes config.

**Optional MQTT** (`protocol: mqtt` devices). It starts only when `MQTT_BROKER_URL` is set and
`paho-mqtt` is installed. Topics: `greenhouse/devices/{device_id}/reading` (device to backend,
`{"value": 0.41, "unit": "vwc"}`) and `greenhouse/devices/{device_id}/config` (backend to
device, retained `{"sampling_interval_seconds": 30, "tracking_enabled": true}`, published when
`PATCH /api/devices/{id}/sampling` changes an mqtt device). Start the broker profile:

```powershell
docker compose -f docker-compose.yml -f docker-compose.mqtt.yml --profile mqtt up -d
docker compose -f docker-compose.yml -f docker-compose.mqtt.yml exec backend python scripts/mqtt_publish_demo.py <device_id> 0.41
```

A plain `docker compose up` never starts the broker.

**Tests:** stop the backend (its sampler writes to the same database), then
`docker compose run --rm backend sh -c "pip install -q pytest httpx && python -m pytest tests -q"`.

See `docs/schema.md` for the migration chain and the delete behaviour of each foreign key.