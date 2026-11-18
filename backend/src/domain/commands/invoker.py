from __future__ import annotations

from typing import Optional
from uuid import UUID

from src.domain.actuators.errors import PolicyViolationError
from src.domain.actuators.ports import ActuatorPort
from src.domain.commands.base import (
    FAILED,
    SUCCESS,
    Command,
    CommandResult,
    UnknownCommandError,
)
from src.domain.commands.light import SetLightLevelCommand
from src.domain.commands.pump import StartPumpCommand, StopPumpCommand

# The registry maps the type string to its class. Add a command by writing a
# class and listing it here; the invoker never branches on the type.
REGISTRY: dict[str, type[Command]] = {
    cls.command_type: cls
    for cls in (StartPumpCommand, StopPumpCommand, SetLightLevelCommand)
}


def known_command_types() -> list[str]:
    return sorted(REGISTRY)


class CommandInvoker:
    def __init__(self, registry: Optional[dict[str, type[Command]]] = None) -> None:
        self._registry = registry if registry is not None else REGISTRY

    def create(self, command_type: str, device_id: UUID, payload: Optional[dict] = None) -> Command:
        try:
            cls = self._registry[command_type]
        except KeyError:
            raise UnknownCommandError(
                f"unknown command type '{command_type}'; known: {', '.join(sorted(self._registry))}"
            ) from None
        return cls(device_id, payload)

    def invoke(self, command: Command, port: ActuatorPort) -> CommandResult:
        """Runs the command on the port. A policy block or an adapter error is a
        failed result, not an exception."""
        try:
            command.execute(port)
        except PolicyViolationError as exc:
            return CommandResult(FAILED, exc.message)
        except Exception as exc:
            return CommandResult(FAILED, str(exc))
        return CommandResult(SUCCESS)