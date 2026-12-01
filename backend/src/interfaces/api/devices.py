import logging
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.application.alerts.wiring import build_event_bus
from src.application.readings.dto import (
    DeviceReadingRequest,
    ReadingDto,
    SamplingConfigResponse,
    SamplingResponse,
    SamplingUpdateRequest,
)
from src.application.readings.service import DeviceNotFoundError, ReadingIngest
from src.infrastructure.adapters.sensors.mqtt import MqttSensorAdapter
from src.infrastructure.mqtt.subscriber import broker
from src.infrastructure.persistence.models import DeviceRow
from src.infrastructure.persistence.reading_repository import ReadingRepository
from src.infrastructure.persistence.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/devices", tags=["devices"])

MIN_INTERVAL_SECONDS = 5


@router.get(
    "/{device_id}/sampling",
    response_model=SamplingConfigResponse,
    summary="Device HTTP: read the stored sampling interval and tracking flag",
)
def get_sampling(device_id: UUID, db: Session = Depends(get_db)):
    device = db.get(DeviceRow, device_id)
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="device not found")
    return SamplingConfigResponse(
        sampling_interval_seconds=device.sampling_interval_seconds,
        tracking_enabled=device.tracking_enabled,
    )


@router.patch(
    "/{device_id}/sampling",
    response_model=SamplingResponse,
    summary="Update a device's sampling interval and tracking flag",
)
def update_sampling(device_id: UUID, req: SamplingUpdateRequest, db: Session = Depends(get_db)):
    if req.sampling_interval_seconds < MIN_INTERVAL_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"sampling_interval_seconds must be at least {MIN_INTERVAL_SECONDS}",
        )
    device = db.get(DeviceRow, device_id)
    if device is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="device not found")
    protocol = (device.default_config or {}).get("protocol", "simulation")
    try:
        device.sampling_interval_seconds = req.sampling_interval_seconds
        device.tracking_enabled = req.tracking_enabled
        db.commit()
        db.refresh(device)
    except Exception:
        db.rollback()
        raise
    # Only protocol=mqtt devices follow a retained config message, and only when the
    # broker link is running. An http device reads the columns with GET instead.
    if protocol == "mqtt":
        broker.publish_config(device.id, device.sampling_interval_seconds, device.tracking_enabled)
    return SamplingResponse(
        id=device.id,
        sampling_interval_seconds=device.sampling_interval_seconds,
        tracking_enabled=device.tracking_enabled,
    )


@router.post(
    "/{device_id}/readings",
    response_model=ReadingDto,
    status_code=status.HTTP_201_CREATED,
    summary="Device HTTP: post one reading (translated, stored with source http)",
)
def post_reading(device_id: UUID, body: DeviceReadingRequest, db: Session = Depends(get_db)):
    # Translate with the shared Phase 5 translator, then ingest. The route publishes
    # nothing itself: ingest publishes reading.created when tracking is on.
    ingest = ReadingIngest(ReadingRepository(db), bus=build_event_bus(db))
    reading = MqttSensorAdapter.translate(
        device_id,
        {"value": body.value, "unit": body.unit},
        datetime.now(timezone.utc),
        source="http",
    )
    try:
        return ingest.record_translated(reading)
    except DeviceNotFoundError as exc:
        logger.warning("dropping a reading for unknown device %s", device_id)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="device not found") from exc