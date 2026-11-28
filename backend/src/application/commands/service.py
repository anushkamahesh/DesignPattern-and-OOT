from __future__ import annotations

from datetime import datetime
from typing import Callable, Optional
from uuid import UUID

from src.application.commands.dto import CommandLogDto
from src.application.devices.apply_service import build_actuator_port
from src.application.devices.service import ActuatorNotFoundError
from src.domain.actuators.context import ActuatorContext
from src.domain.actuators.ports import ActuatorPort
from src.domain.actuators.state import INITIAL_STATE, IllegalTransitionError
from src.domain.commands.base import FAILED, REJECTED, SUCCESS, CommandResult
from src.domain.commands.invoker import CommandInvoker
from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged, CommandFailed


def to_command_dto(row) -> CommandLogDto:
    return CommandLogDto(
        id=row.id,
        command_type=row.command_type,
        device_id=row.device_id,
        payload=dict(row.payload or {}),
        status=row.status,
        error_message=row.error_message,
        created_at=row.created_at,
    )


class CommandService:
    """The one place a command is run: it checks the state guard, executes on the
    decorated port, updates the state, and writes command_log. A failed command and a
    saved state change are published as events. Routers call this, never an adapter."""

    def __init__(
        self,
        state_repo,
        execution_log_repo,
        command_log_repo,
        invoker: Optional[CommandInvoker] = None,
        clock: Optional[Callable[[], datetime]] = None,
        inner: Optional[ActuatorPort] = None,
        bus: Optional[EventBus] = None,
    ) -> None:
        self._states = state_repo
        self._executions = execution_log_repo
        self._commands = command_log_repo
        self._invoker = invoker or CommandInvoker()
        self._clock = clock
        self._inner = inner
        self._bus = bus

    def _record_execution(self, device_id: UUID, success: bool, policies: list[str], message: Optional[str]) -> None:
        self._executions.insert(device_id, success, policies, message)

    def _publish(self, event) -> None:
        if self._bus is not None:
            self._bus.publish(event)

    def execute(self, command_type: str, device_id: UUID, payload: Optional[dict]) -> CommandLogDto:
        # 1. missing device, or a device that is not an actuator -> not found
        found = self._states.get_actuator(device_id)
        if found is None:
            raise ActuatorNotFoundError(f"actuator {device_id} not found")
        device, stored_state = found
        # Copy what the events need before commits expire the ORM row.
        device_pk, location_id, zone_id = device.id, device.location_id, device.zone_id

        # 2. unknown type or bad payload -> error, and no command_log row
        command = self._invoker.create(command_type, device_id, payload)

        # 3. not allowed in the saved state -> rejected; no apply, no state write
        ctx = ActuatorContext(device_pk, stored_state or INITIAL_STATE)
        if command.command_type not in ctx.allowed_commands:
            message = (
                f"'{command.command_type}' is not allowed while {ctx.state}; "
                f"allowed: {', '.join(ctx.allowed_commands)}"
            )
            row = self._commands.insert(command.command_type, device_pk, command.payload, REJECTED, message)
            return to_command_dto(row)

        # 4. execute on the Phase 9 stack (logging -> max run time -> adapter)
        port = build_actuator_port(
            self._states.get_state_info, self._record_execution, self._clock, self._inner
        )
        result = self._invoker.invoke(command, port)

        # 5. after a completed apply, move the state only if the target differs
        if result.status == SUCCESS and command.target_state != ctx.state:
            previous = ctx.state
            try:
                ctx.transition_to(command.target_state)
                self._states.save_state(device_pk, ctx.state)
            except IllegalTransitionError as exc:
                result = CommandResult(FAILED, str(exc))
            else:
                self._publish(
                    ActuatorStateChanged(
                        state=ctx.state,
                        previous_state=previous,
                        device_id=device_pk,
                        location_id=location_id,
                        zone_id=zone_id,
                    )
                )

        row = self._commands.insert(
            command.command_type, device_pk, command.payload, result.status, result.error_message
        )
        if result.status == FAILED:
            self._publish(
                CommandFailed(
                    command_type=command.command_type,
                    message=result.error_message or "Command failed",
                    device_id=device_pk,
                    location_id=location_id,
                    zone_id=zone_id,
                )
            )
        return to_command_dto(row)

    def list_commands(self, limit: int = 50) -> list[CommandLogDto]:
        return [to_command_dto(r) for r in self._commands.list_recent(limit)]