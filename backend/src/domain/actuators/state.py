from __future__ import annotations

OFF = "off"
IDLE = "idle"
RUNNING = "running"
ERROR = "error"
MAINTENANCE = "maintenance"

STATES: tuple[str, ...] = (OFF, IDLE, RUNNING, ERROR, MAINTENANCE)
INITIAL_STATE = IDLE

# state -> {command: target state}. These are the lifecycle edges; anything not
# listed is illegal. Within one state each command leads to a different target.
TRANSITIONS: dict[str, dict[str, str]] = {
    OFF: {"power_on": IDLE, "report_fault": ERROR},
    IDLE: {
        "start_pump": RUNNING,
        "power_off": OFF,
        "enter_maintenance": MAINTENANCE,
        "report_fault": ERROR,
    },
    RUNNING: {"stop_pump": IDLE, "report_fault": ERROR},
    ERROR: {"reset": IDLE, "power_off": OFF},
    MAINTENANCE: {"exit_maintenance": IDLE, "report_fault": ERROR},
}

# Phase 10: commands that are allowed in some states but are not lifecycle edges.
# command -> {state: resulting state}. set_light_level turns an idle light on (it
# ends up running) and, on a light that is already running, only changes the
# level, so the state stays running. A result equal to the current state is not a
# transition.
LEVEL_COMMANDS: dict[str, dict[str, str]] = {
    "set_light_level": {IDLE: RUNNING, RUNNING: RUNNING},
}


class UnknownStateError(ValueError):
    """The state name is not one of the known states."""


class IllegalTransitionError(ValueError):
    """The requested move is not in the transition table."""


def validate_state(state: str) -> str:
    if state not in TRANSITIONS:
        raise UnknownStateError(f"unknown state '{state}'; known: {', '.join(STATES)}")
    return state


def allowed_commands(state: str) -> list[str]:
    validate_state(state)
    level = [cmd for cmd, table in LEVEL_COMMANDS.items() if state in table]
    return list(TRANSITIONS[state]) + level


def allowed_targets(state: str) -> list[str]:
    """Lifecycle targets only (the moves in TRANSITIONS)."""
    return list(TRANSITIONS[validate_state(state)].values())


def target_for_command(state: str, command: str) -> str:
    validate_state(state)
    table = TRANSITIONS[state]
    if command in table:
        return table[command]
    level = LEVEL_COMMANDS.get(command)
    if level is not None and state in level:
        return level[state]
    raise IllegalTransitionError(
        f"command '{command}' is not allowed while {state}; "
        f"allowed: {', '.join(allowed_commands(state))}"
    )


def check_transition(state: str, target: str) -> None:
    validate_state(state)
    validate_state(target)
    if target not in TRANSITIONS[state].values():
        raise IllegalTransitionError(
            f"cannot move from {state} to {target}; "
            f"allowed targets from {state}: {', '.join(allowed_targets(state))}"
        )