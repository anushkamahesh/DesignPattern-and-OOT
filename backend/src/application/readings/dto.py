from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ReadingDto(BaseModel):
    device_id: UUID
    value: float
    unit: str
    source: str
    recorded_at: datetime


class SamplingUpdateRequest(BaseModel):
    sampling_interval_seconds: int
    tracking_enabled: bool


class SamplingResponse(BaseModel):
    id: UUID
    sampling_interval_seconds: int
    tracking_enabled: bool


class SamplingConfigResponse(BaseModel):
    sampling_interval_seconds: int
    tracking_enabled: bool


class DeviceReadingRequest(BaseModel):
    value: float = Field(ge=-999999.0, le=999999.0)
    unit: str = Field(min_length=1, max_length=32)