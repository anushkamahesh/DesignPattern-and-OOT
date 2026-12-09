Phase 7 — Facade questions
Pattern / focus: Facade.

Read first: Guide 07 · Requirements

How to answer
Use your own wording. Do not paste teaching-example types (for example a video publish pipeline) as if they were your greenhouse classes.
When a question asks about this application, refer to the location overview, the facade, and the dashboard Overview page from the lab.
Short answers are fine when the question is narrow. Write a few sentences when it asks you to explain or compare.
Write each answer inside the matching Your Answer note. Replace the placeholder; leave the question text unchanged.
A. Pattern
State the intent of Facade in plain language. What problem appears when every HTTP handler (or every UI screen) repeats the same multi-step dance across repositories and services?
Note

Your Answer

(A facade gives callers one simple entry point to a group of collaborating classes. Without it, every handler or screen repeats the same multi-step routine: load the location, fetch its devices, fetch readings, look up the strategy, and assemble the result. That duplication means a change to the query shape has to be fixed in many places, and each copy can drift or contain its own bugs.)

A facade orchestrates collaborators. What should it not become (a god object that owns all domain logic)? Where should irrigation policy, sensor translation, and persistence stay instead?
Note

Your Answer

(It should only orchestrate: call the collaborators in the right order and combine their results. It must not become a god object that owns the rules itself. Irrigation policy stays in the strategy classes, sensor translation stays in the adapters, and persistence stays in the repositories. If the facade starts deciding when to water or writing SQL, it has taken over jobs that belong elsewhere.)

When should you use Facade, and when should you skip it (a single repository call is enough; or you actually need to translate a mismatched interface)?
Note

Your Answer

(Use it when one use case needs several subsystem calls that always go together, especially when more than one caller needs them. Skip it when a single repository call is enough, because the facade would only be a pointless pass-through. Also skip it when the real problem is an incompatible interface that needs translating. That calls for an Adapter, not a Facade.)

B. This phase of the application
What does GET /api/locations/{location_id}/overview return? Name the main pieces of the overview DTO: location, assigned device counts, and zones (thresholds, assigned devices, and those devices’ latest readings, including tracking_enabled and sampling_interval_seconds), plus strategy key and last recommendation. Why may those reading rows come from the sampler or MQTT ingest, not only from POST /read? Why is overview scoped by location_id?
Note

Your Answer

(The location itself, the count of assigned devices,a list of zones, each with its thresholds, its assigned devices, and those devices latest readings (including tracking_enabled and sampling_interval_seconds) )
The latest readings may come from the background sampler or MQTT ingest, not only from POST /read, because readings are stored no matter how they arrive. The overview shows the newest stored value, whatever its source. It is scoped by location_id because a location is the natural unit of a greenhouse. This keeps the response small, matches what the user is looking at, and stops one location's data from mixing with another's.

Why does this phase not require a new business table? What already exists from Phases 2–6 that the facade only composes?
Note

Your Answer

(Everything the overview shows already exists from Phases 2–6: locations, zones, devices and assignments, stored readings, strategy settings, and saved recommendations. The facade adds no new business data. It only reads and combines what is already there into one view.)

The overview HTTP handler should call only the facade, not reading/strategy/device repositories directly. Why? How does that help tests and later changes to the query shape?
Note

Your Answer

(The handler should only handle HTTP concerns: parse the id, call the facade, and return the result or an error. This keeps the orchestration out of the router. Tests can fake one facade instead of mocking several repositories, and the facade can be tested on its own. If the overview needs a new field or a different query, only the facade changes and the handler stays the same.)

The location selector may use the existing locations list. The Overview cards come from one overview fetch, and Refresh repeats that same fetch. Why must the React page not stitch device, reading, and automation calls together to build the same snapshot? How does a new reading or a saved strategy show up on overview without extra frontend glue?
Note

Your Answer

(If the page stitched together device, reading, and automation calls itself, the frontend would repeat the orchestration the facade exists to hide. It would also make many requests, risk showing an inconsistent snapshot, and break whenever the backend changes. With one overview fetch, Refresh just repeats that call. A new reading or a saved strategy is already stored in the database, so the next overview fetch includes it with no extra frontend code.)

C. Compare, contrast, and scenarios
Contrast Facade with Adapter. One makes an existing interface usable; the other makes a subsystem simpler to call. Which is which, and how do both appear in this greenhouse app (Phase 5 vs Phase 7)?
Note

Your Answer

(An Adapter makes an existing, mismatched interface usable. A Facade makes a whole subsystem simpler to call. In this app, Phase 5 is the Adapter: it translates the sensor or device interface into what the app expects. Phase 7 is the Facade: the location overview facade hides the repositories and services behind one overview call.)

This phase mentions N+1 queries. What is an N+1 problem in an overview that lists latest readings for many devices, and what can the facade (or its repository) do about it without putting SQL in the router?
Note

Your Answer

(An N+1 problem happens when the code loads the list of devices with one query, then runs one more query per device to get its latest reading. For N devices that is N+1 queries, which gets slow as the list grows. The facade can ask its repository for the latest readings of all the location's devices in one batched query, using a join or an IN list. It can then match the rows to devices in memory. The SQL stays in the repository, not the router.)

A classmate hides every error behind a generic “overview failed,” so a missing location, a DB outage, and a strategy error look the same. Why is that a trap for a facade?
Note

Your Answer

(A facade sits on top of many collaborators, so many different things can go wrong. A missing location is a 404, a database outage is a 5xx, and a strategy error is a different case again. If they all collapse into one generic error, the client can't react properly: React can't show "location not found" versus "try again later". Developers also lose the cause when debugging. The facade should let distinct errors (or typed exceptions) through so the handler can map each to the right status code and message.)
