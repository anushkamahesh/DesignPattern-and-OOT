from __future__ import annotations

from src.domain.actuators.state import RUNNING
from src.domain.commands.base import Command, InvalidCommandPayloadError


class SetLightLevelCommand(Command):
    """Sets a light level between 0 and 1. On an idle light it turns the light on
    (state running); on a running light it only changes the level."""

    command_type = "set_light_level"
    target_state = RUNNING

    def validate(self) -> None:
        level = self.payload.get("level")
        if level is None:
            raise InvalidCommandPayloadError("set_light_level needs a 'level' between 0 and 1")
        if isinstance(level, bool) or not isinstance(level, (int, float)):
            raise InvalidCommandPayloadError("level must be a number between 0 and 1")
        if not 0 <= level <= 1:
            raise InvalidCommandPayloadError("level must be between 0 and 1")