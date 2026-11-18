# Command pattern: actuator commands

## Intent

A command turns a request ("start this pump", "set this light to 0.5") into an
object. The object knows what to do and what state it leads to, so it can be
created from a string, checked, executed, and recorded afterwards. The caller that
triggers it does not need to know how it is carried out.

## The parts

- **Command**: `domain/commands/base.py`. It holds `device_id` and `payload`,
  declares its `command_type` and `target_state`, and has `execute(port)`.
  `StartPumpCommand`, `StopPumpCommand` and `SetLightLevelCommand` are the
  concrete commands. `SetLightLevelCommand` also validates its payload (a `level`
  from 0 to 1).
- **Receiver**: the Phase 9 `ActuatorPort`. `execute(port)` calls
  `port.apply(...)`, and the port is the decorated stack (logging, max run time,
  simulation adapter).
- **Registry and invoker**: `domain/commands/invoker.py`. A registry maps the type
  string to the class. `CommandInvoker.create` looks the class up and builds the
  command; `invoke` runs it and turns a policy block or an adapter error into a
  failed result. The invoker never branches on `command_type`, so a new command is
  a new class plus one registry entry.
- **Client**: `CommandService` in `application/commands/service.py`.

## What one POST does

`POST /api/commands` goes through `CommandService.execute`, in this order:

1. A missing device, or a device that is not an actuator, is not found (404).
2. An unknown type or an invalid payload is a 400, and no row is written.
3. If the command is not in `allowed_commands` for the saved state, a `rejected`
   row is written and the request stops (409). There is no `apply` and no state
   change.
4. Otherwise the command executes on the Phase 9 port. A policy block (`Max run
   time exceeded`) or an adapter error writes a `failed` row (200) and leaves
   `actuator_states` unchanged. The decorator has already written its own row in
   `actuator_execution_log`.
5. After a completed apply the state moves through `ActuatorContext` only when the
   command's `target_state` differs from the current state, and then a `success`
   row is written (200). `set_light_level` on a light that is already running does
   not transition.

Every attempt that reaches step 3 or later is stored in `command_log` with its
type, device, payload, status and error message, so the table is an audit trail.
`GET /api/commands` lists it newest first.

## Why not call the port from the router

If the router called `ActuatorPort.apply` directly, the state guard, the audit row
and the state update would each have to be repeated in every handler that sends a
command, and one of them would be forgotten. With commands there is one path:
the router only maps HTTP, and the service does the rest. A rejected command can
never flip the state, because step 3 happens before anything is executed.

## How it fits State and Decorator

- State (Phase 8) answers whether a command is allowed. `allowed_commands` comes
  from the transition table, plus `set_light_level`, which is allowed when the
  actuator is idle or running and is not a lifecycle edge of its own.
- Decorator (Phase 9) adds policies around the port. A command does not know how
  many wrappers are stacked.
- Command (this phase) is the request itself and its audit record.

## Exercise: add a command

To add `set_pump_speed`: write a class with `command_type`, `target_state` and an
optional `validate`, add it to `REGISTRY`, and add the command to the state rule
(a row in `TRANSITIONS` if it moves the lifecycle, or an entry in `LEVEL_COMMANDS`
if it does not). The service, the API and `command_log` need no change.