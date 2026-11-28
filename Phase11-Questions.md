Pattern / focus: Observer.

Read first: Guide 11 · Requirements

How to answer
Use your own wording. Do not paste teaching-example types (for example live auction bids) as if they were your greenhouse classes.
When a question asks about this application, refer to the event bus, alerts, publishers, and the event feed from the lab.
Short answers are fine when the question is narrow. Write a few sentences when it asks you to explain or compare.
Write each answer inside the matching Your Answer note. Replace the placeholder; leave the question text unchanged.
A. Pattern
State the intent of Observer in plain language. What is a one-to-many dependency here, and why must the subject notify dependents without knowing their concrete classes?
Note

Your Answer

(Observer allows one object to notify multiple other objects when something happens. One object (the subject) sends an event, and multiple subscribers can react to it. The subject does not need to know who the subscribers are or what they do, making the code more flexible.)

Name the participants (subject / event bus, observer / subscriber, concrete observers, event, publisher). What does subscribe / unsubscribe / publish (or notify) each do? This example’s EventBus implements subscribe and publish only.
Note

Your Answer

(The EventBus is the subject that distributes events. Subscribers are observers that listen for events. Concrete observers are the actual classes that handle events, such as alert persistence or metrics. An event represents something that happened. Subscribe registers a listener, unsubscribe removes a listener, and publish sends an event to the registered subscribers.)

When should you use Observer, and when should you skip it (only one listener forever; or you need a strict multi-step workflow with guaranteed order)?
Note

Your Answer

(Observer is useful when several parts of the application need to react to the same event without being tightly connected. It should be avoided if there will only ever be one listener or if the application needs a strict workflow with guaranteed steps and order.)

B. This phase of the application
Give at least two domain events you publish in this lab, including reading.created (only when tracking_enabled is true), a threshold-crossed event, command-failed, and ActuatorStateChanged. The persistence subscriber stores state.changed only when that state is error. Who publishes reading.created, and why do a manual read, the simulation sampler, and MQTT translation share that one ingest publish? Why must a publisher not import the alerts repository or the UI?
Note

Your Answer

(Examples are reading.created, threshold.crossed, command.failed and ActuatorStateChanged. ReadingIngest publishes reading.created. Manual readings, simulation and MQTT use the same ingest process. Publishers should not depend on the UI or alert repository.)

What does AlertPersistenceSubscriber (or your equivalent) do when it handles an event? Name the three stored rows: threshold.crossed / warning / Moisture below zone low, command.failed / warning / the failure message, and state.changed / critical / Actuator entered error. Why do alerts live in the alerts table so the event feed still shows them after a refresh?
Note

Your Answer

(It saves alerts into the database: threshold.crossed (warning), command.failed (warning) and state.changed (critical). Alerts are stored in the database so they remain visible after refreshing.)

The dashboard Event feed polls GET /api/alerts every 5 seconds in this phase. services/realtime.ts is only a stub. Why is full WebSocket not required in this phase? What should Phase 12 plug into so you do not re-implement pub/sub inside socket handlers? Phase 12 subscribes a dashboard socket to this same bus, and the example publishes AlertCreated after each insert for that socket.
Note

Your Answer

(WebSocket is not needed because the dashboard polls the API every five seconds. Phase 12 can subscribe the dashboard socket to the same EventBus instead of creating separate event logic.)

Describe the must-demo path: a tracked low-moisture reading leads to an alert row that appears in the feed after poll. Which objects collaborate (reading pipeline → bus → subscriber → API → UI), and which object must not write the alert directly? What is stored, and what is not published, when tracking_enabled is false?
Note

Your Answer

(A low-moisture reading is processed by ReadingIngest, published to the bus, handled by subscribers and saved as an alert. The API returns it and the UI displays it. The reading pipeline must not save alerts directly. If tracking_enabled is false, the reading is stored, but reading.created is not published.)


C. Compare, contrast, and scenarios
Contrast Observer with Facade. Facade simplifies calling into a subsystem. Observer fans out notifications after something happened. How do both appear in this greenhouse (Phase 7 overview vs this phase)?
Note

Your Answer

(Command represents an action, while Observer communicates what happened. execute() can publish an event through the bus without knowing who saves the alert.)

Contrast Observer with Command. Command captures intent to act. Observer propagates outcomes. How can execute() publish an event without the command class knowing who persists alerts?
Note

Your Answer

(If one subscriber fails, others may not receive the event. The EventBus should catch and log each subscriber's error and continue to the next subscriber.)

One subscriber throws during notify / publish and aborts the loop, so later subscribers never run. Why is that a trap? What should the bus do so a failing alert writer does not block metrics (or later WebSocket) subscribers?
Note

Your Answer

(Write your answer here.)
