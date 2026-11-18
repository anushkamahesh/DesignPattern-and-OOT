from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from typing import ClassVar, Optional
from uuid import UUID

from src.domain.actuators.ports import ActuatorPort

SUCCESS = "success"
FAILED = "failed"
REJECTED = "rejected"


class UnknownCommandError(ValueError):
    """The command type is not registered."""


class InvalidCommandPayloadError(ValueError):
    """The payload does not fit the command."""


@dataclass(frozen=True)
class CommandResult:
    status: str  # "success" | "failed" ("rejected" is decided before execute)
    error_message: Optional[str] = None


class Command(ABC):
    """A request to an actuator, as an object. It knows its type, the state it
    leads to, and how to execute itself on a port. It does not know about HTTP,
    the database or the decorators wrapped around the port."""

    command_type: ClassVar[str]
    target_state: ClassVar[str]

    def __init__(self, device_id: UUID, payload: Optional[dict] = None) -> None:
        self.device_id = device_id
        self.payload = dict(payload or {})
        self.validate()

    def validate(self) -> None:
        """Hook: raise InvalidCommandPayloadError for a payload that does not fit."""

    def execute(self, port: ActuatorPort) -> None:
        port.apply(self.device_id, self.command_type, self.payload)