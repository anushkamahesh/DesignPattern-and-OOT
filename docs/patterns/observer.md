# Observer pattern: events and alerts

## Intent

Some code needs to announce that something happened (a reading arrived, a command
failed, an actuator changed state) without knowing who cares. Observer solves this
with publish/subscribe: the publisher hands an event to a bus, and any number of
subscribers react to it. The publisher never calls the code that reacts, so new
reactions can be added without touching it.

## The events

Plain objects in `domain/events/events.py`. Each carries the device's `device_id`,
`location_id` and `zone_id` as they were when it was published. Both ids are None
for an unassigned device. No zone is ever invented.

| Event | Published when |
|---|---|
| `ReadingCreated` (`reading.created`) | a reading is stored, and the device has `tracking_enabled` |
| `ThresholdCrossed` (`threshold.crossed`) | a moisture reading is strictly below its zone's low threshold |
| `CommandFailed` (`command.failed`) | a command ends as `failed` (a policy block or an adapter error) |
| `ActuatorStateChanged` (`state.changed`) | a new actuator state is saved |

## The bus

`EventBus` (`domain/events/bus.py`) has `subscribe(event_class, handler)` and
`publish(event)`. Handlers for one event class run in subscription order. A handler
that raises is logged and skipped, so a broken subscriber can never break a sensor
read, a command, or the handlers after it. There is no unsubscribe.

## The subscribers

- `MoistureThresholdSubscriber` listens for `ReadingCreated`. It publishes
  `ThresholdCrossed` only when the unit is `vwc`, the zone is set, and the value is
  strictly below that zone's low threshold. A reading with no zone publishes nothing.
- `AlertPersistenceSubscriber` turns events into `alerts` rows, all with status
  `active`:

| Event | Severity | Message |
|---|---|---|
| `threshold.crossed` | warning | `Moisture below zone low` |
| `command.failed` | warning | the failure message (`Max run time exceeded` for the policy block) |
| `state.changed`, only when the new state is `error` | critical | `Actuator entered error` |

A rejected command is not published: it is an illegal request, not a failure of the
actuator. A state change to anything other than `error` is not an alert.

## The publishers

`ReadingIngest`, `CommandService` and `ActuatorStateService` publish events. They
depend on `EventBus` and the event classes only. They do not import the alert
repository, the alert subscribers, FastAPI, or anything in the UI, and a test checks
this.

`ReadingIngest` is the only place `reading.created` is published. A manual
`POST /read`, the simulation sampler and a translated MQTT payload all end in the same
`_store` method, so there is one publish rule and no separate path for the sampler.
With `tracking_enabled` false the row is still stored but nothing is published.

## Wiring

`build_event_bus(session)` in `application/alerts/wiring.py` is the composition root.
It creates a bus for one unit of work (a request or a sampler tick) and registers both
subscribers on it. Routers and the sampler pass that bus into the publishers. Phase 12
adds its WebSocket subscriber in the same factory.

## Alerts and the API

Alerts are stored in the `alerts` table, so the feed survives a refresh. Its
`location_id`, `zone_id` and `device_id` are nullable foreign keys with
`ON DELETE SET NULL`: deleting a location keeps the alert but clears its scope.
`GET /api/alerts` lists them newest first, with `status` (`active` by default,
`resolved` or `all`; anything else is a 400), `limit`, `since`, `location_id` and
`zone_id`. The `#events` panel polls it every 5 seconds. That poll is temporary:
`realtime.ts` is the stub where the Phase 12 WebSocket will deliver the same events.

## Why a bus and not direct calls

If `ReadingIngest` called the alert repository itself, every new reaction (a metric, a
notification, a WebSocket push) would mean editing the ingest code, and the ingest
code would depend on all of them. With the bus the publisher stays the same and each
reaction is a new subscriber.

## Exercise: add a subscriber

To count commands per device, write a `MetricsSubscriber` with a handler for
`CommandFailed`, register it in `build_event_bus`, and add a unit test that publishes
the event on a real `EventBus`. No publisher changes.