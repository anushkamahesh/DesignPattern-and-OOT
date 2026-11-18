import math
import uuid

import pytest

import src.domain.actuators.state as rules
from src.domain.actuators.context import ActuatorContext
from src.domain.actuators.errors import PolicyViolationError
from src.domain.commands.base import FAILED, SUCCESS, InvalidCommandPayloadError, UnknownCommandError
from src.domain.commands.invoker import REGISTRY, CommandInvoker, known_command_types
from src.domain.commands.light import SetLightLevelCommand
from src.domain.commands.pump import StartPumpCommand, StopPumpCommand


class FakePort:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def apply(self, device_id, command, payload):
        if self.error is not None:
            raise self.error
        self.calls.append((device_id, command, payload))


def test_registry_maps_each_type_to_its_class():
    assert REGISTRY == {
        "start_pump": StartPumpCommand,
        "stop_pump": StopPumpCommand,
        "set_light_level": SetLightLevelCommand,
    }
    assert known_command_types() == ["set_light_level", "start_pump", "stop_pump"]


def test_invoker_creates_the_registered_class():
    device = uuid.uuid4()
    cmd = CommandInvoker().create("start_pump", device, {"a": 1})
    assert isinstance(cmd, StartPumpCommand)
    assert cmd.device_id == device and cmd.payload == {"a": 1}


def test_unknown_type_is_rejected_before_anything_runs():
    with pytest.raises(UnknownCommandError):
        CommandInvoker().create("banana", uuid.uuid4())


def test_each_command_forwards_its_type_and_payload_to_the_port():
    device = uuid.uuid4()
    for cls, payload in (
        (StartPumpCommand, {}),
        (StopPumpCommand, {"x": 1}),
        (SetLightLevelCommand, {"level": 0.5}),
    ):
        port = FakePort()
        cls(device, payload).execute(port)
        assert port.calls == [(device, cls.command_type, payload)]


def test_target_states():
    assert StartPumpCommand.target_state == "running"
    assert StopPumpCommand.target_state == "idle"
    assert SetLightLevelCommand.target_state == "running"


def test_invoke_success():
    result = CommandInvoker().invoke(StartPumpCommand(uuid.uuid4()), FakePort())
    assert result.status == SUCCESS and result.error_message is None


def test_invoke_policy_violation_is_a_failure_with_the_policy_message():
    port = FakePort(error=PolicyViolationError("maxRunTime", "Max run time exceeded"))
    result = CommandInvoker().invoke(StopPumpCommand(uuid.uuid4()), port)
    assert result.status == FAILED and result.error_message == "Max run time exceeded"


def test_invoke_other_error_is_a_failure():
    result = CommandInvoker().invoke(StartPumpCommand(uuid.uuid4()), FakePort(error=RuntimeError("boom")))
    assert result.status == FAILED and result.error_message == "boom"


@pytest.mark.parametrize(
    "payload",
    [{}, {"level": None}, {"level": "banana"}, {"level": True}, {"level": -0.1}, {"level": 1.5}, {"level": math.nan}],
)
def test_invalid_light_levels_are_rejected(payload):
    with pytest.raises(InvalidCommandPayloadError):
        SetLightLevelCommand(uuid.uuid4(), payload)


@pytest.mark.parametrize("level", [0, 0.5, 1, 1.0])
def test_valid_light_levels(level):
    assert SetLightLevelCommand(uuid.uuid4(), {"level": level}).payload == {"level": level}


@pytest.mark.parametrize(
    "state,allowed",
    [("idle", True), ("running", True), ("off", False), ("error", False), ("maintenance", False)],
)
def test_set_light_level_is_allowed_only_when_idle_or_running(state, allowed):
    assert ("set_light_level" in rules.allowed_commands(state)) is allowed


def test_set_light_level_while_running_does_not_transition():
    assert ActuatorContext(uuid.uuid4(), "running").apply_command("set_light_level") == "running"


def test_set_light_level_while_idle_turns_it_on():
    assert ActuatorContext(uuid.uuid4(), "idle").apply_command("set_light_level") == "running"


def test_set_light_level_while_off_is_illegal_and_keeps_the_state():
    ctx = ActuatorContext(uuid.uuid4(), "off")
    with pytest.raises(rules.IllegalTransitionError):
        ctx.apply_command("set_light_level")
    assert ctx.state == "off"


def test_the_level_command_is_not_a_lifecycle_edge():
    lifecycle_commands = [cmd for table in rules.TRANSITIONS.values() for cmd in table]
    assert "set_light_level" not in lifecycle_commands
    with pytest.raises(rules.IllegalTransitionError):
        ActuatorContext(uuid.uuid4(), "running").transition_to("running")