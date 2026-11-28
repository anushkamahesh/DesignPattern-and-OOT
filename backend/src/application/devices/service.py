from __future__ import annotations

from typing import Optional
from uuid import UUID

from src.application.devices.dto import ActuatorDto
from src.domain.actuators.context import ActuatorContext
from src.domain.actuators.state import INITIAL_STATE
from src.domain.events.bus import EventBus
from src.domain.events.events import ActuatorStateChanged


class ActuatorNotFoundError(LookupError):
    """No actuator with that id (a sensor id counts as not found)."""


def _to_dto(device, stored_state: str | None) -> ActuatorDto:
    # No stored row yet reads as the initial state. Reads never write.
    ctx = ActuatorContext(device.id, stored_state or INITIAL_STATE)
    return ActuatorDto(
        id=device.id,
        device_type=device.device_type,
        role=device.role,
        display_name=device.display_name,
        device_family=device.device_family,
        zone_id=device.zone_id,
        location_id=device.location_id,
        state=ctx.state,
        allowed_commands=ctx.allowed_commands,
        allowed_targets=ctx.allowed_targets,
    )


class ActuatorStateService:
    """Lists actuators and performs guarded state transitions. A saved transition is
    published as ActuatorStateChanged."""

    def __init__(self, repo, bus: Optional[EventBus] = None) -> None:
        self._repo = repo
        self._bus = bus

    def list_actuators(self) -> list[ActuatorDto]:
        return [_to_dto(device, state) for device, state in self._repo.list_actuators()]

    def get_actuator(self, device_id: UUID) -> ActuatorDto:
        found = self._repo.get_actuator(device_id)
        if found is None:
            raise ActuatorNotFoundError(f"actuator {device_id} not found")
        return _to_dto(*found)

    def transition(self, device_id: UUID, target: str) -> ActuatorDto:
        found = self._repo.get_actuator(device_id)
        if found is None:
            raise ActuatorNotFoundError(f"actuator {device_id} not found")
        device, stored_state = found

        ctx = ActuatorContext(device.id, stored_state or INITIAL_STATE)
        previous = ctx.state
        location_id, zone_id = device.location_id, device.zone_id  # before the commit expires the row
        ctx.transition_to(target)  # raises before anything is saved
        self._repo.save_state(device.id, ctx.state)
        if self._bus is not None:
            self._bus.publish(
                ActuatorStateChanged(
                    state=ctx.state,
                    previous_state=previous,
                    device_id=device.id,
                    location_id=location_id,
                    zone_id=zone_id,
                )
            )
        return _to_dto(device, ctx.state)