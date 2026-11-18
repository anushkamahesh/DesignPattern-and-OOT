from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class CommandRequest(BaseModel):
    command_type: str
    device_id: UUID
    payload: Optional[dict[str, Any]] = None


class CommandLogDto(BaseModel):
    id: UUID
    command_type: str
    device_id: UUID
    payload: dict[str, Any]
    status: str  # "success" | "failed" | "rejected"
    error_message: Optional[str] = None
    created_at: datetime