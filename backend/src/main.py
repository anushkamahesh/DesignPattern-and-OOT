import asyncio
import logging
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from src.application.alerts.wiring import build_event_bus
from src.application.readings.sampler import SimulationSampler
from src.application.readings.service import ReadingIngest
from src.infrastructure.mqtt.subscriber import broker
from src.infrastructure.persistence.reading_repository import ReadingRepository
from src.infrastructure.persistence.session import SessionLocal
from src.interfaces.api.actuators import router as actuators_router
from src.interfaces.api.alerts import router as alerts_router
from src.interfaces.api.automation import router as automation_router
from src.interfaces.api.commands import router as commands_router
from src.interfaces.api.devices import router as devices_router
from src.interfaces.api.locations import router as locations_router
from src.interfaces.api.overview import router as overview_router
from src.interfaces.api.sensors import router as sensors_router
from src.interfaces.api.ws import router as ws_router

logger = logging.getLogger(__name__)

# How often the background sampler looks for devices whose interval has elapsed. A device
# is still only sampled on its own sampling_interval_seconds.
SAMPLER_TICK_SECONDS = 1


def _sample_once() -> None:
    db = SessionLocal()
    try:
        repo = ReadingRepository(db)
        sampler = SimulationSampler(repo, ReadingIngest(repo, bus=build_event_bus(db)))
        sampler.run_once(datetime.now(timezone.utc))
    except Exception as exc:
        db.rollback()
        logger.warning("sampler tick failed: %s", exc)
    finally:
        db.close()


async def _sampler_loop() -> None:
    while True:
        await asyncio.sleep(SAMPLER_TICK_SECONDS)
        # In a worker thread so the database work never blocks the event loop that
        # serves the dashboard WebSocket.
        await asyncio.to_thread(_sample_once)


@contextmanager
def _ingest_scope():
    """One unit of work for the MQTT subscriber: ingest wired to the same bus factory."""
    db = SessionLocal()
    try:
        yield ReadingIngest(ReadingRepository(db), bus=build_event_bus(db))
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    broker.configure(_ingest_scope)
    broker.start()  # does nothing unless MQTT_BROKER_URL is set
    task = asyncio.create_task(_sampler_loop())
    try:
        yield
    finally:
        task.cancel()
        broker.stop()


app = FastAPI(title="Smart Greenhouse API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sensors_router)
app.include_router(locations_router)
app.include_router(devices_router)
app.include_router(automation_router)
app.include_router(overview_router)
app.include_router(actuators_router)
app.include_router(commands_router)
app.include_router(alerts_router)
app.include_router(ws_router)


@app.get("/health")
@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/")
def read_root():
    return {"message": "Smart Greenhouse API is running"}


SCALAR_PAGE = """<!doctype html>
<html>
  <head><meta charset="utf-8" /><title>Smart Greenhouse API</title></head>
  <body>
    <script id="api-reference" data-url="/openapi.json"></script>
    <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
  </body>
</html>"""


@app.get("/scalar", include_in_schema=False)
def scalar_reference():
    return HTMLResponse(SCALAR_PAGE)