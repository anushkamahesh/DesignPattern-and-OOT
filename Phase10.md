Phase 10 — Command questions
Pattern / focus: Command.

Read first: Guide 10 · Requirements

How to answer
Use your own wording. Do not paste teaching-example types (for example editor undo commands) as if they were your greenhouse classes.
When a question asks about this application, refer to command objects, the invoker, command_log, and the controls UI from the lab.
Short answers are fine when the question is narrow. Write a few sentences when it asks you to explain or compare.
Write each answer inside the matching Your Answer note. Replace the placeholder; leave the question text unchanged.
A. Pattern
State the intent of Command in plain language. What does it mean to objectify a request, and what can you do with that object that you cannot do with a bare actuator.start() call (queue, audit, undo, history)?
Note

Your Answer

(Command means turning an action into an object instead of directly calling a method. This allows us to store, track, queue and undo actions. For example, instead of directly calling actuator.start(), we create a command object that can be executed and recorded in history.)

Name the participants (command, receiver, invoker, client). Who creates the command, who triggers execute(), and who actually changes actuator/hardware state?
Note

Your Answer

(Command: Defines what action should happen.
Receiver: The actuator or hardware that actually performs the action.
Invoker: Calls the command's execute() method.
Client: Creates the command and sends it to the invoker.)

If a command supports undo, when must it capture the data needed to reverse the action? Why is “capture before mutate” critical?
Note

Your Answer

(It must capture the necessary data before changing anything. This is important because after the action, the original state might be lost. For example, before changing a light level, we should save its previous level so we can restore it later.)

B. This phase of the application
Which command types did you implement (for example start_pump, stop_pump, set_light_level)? Why does the HTTP handler create a command and pass it to an invoker (or application service) instead of calling the actuator adapter from the router?
Note

Your Answer

(We implemented commands such as start_pump, stop_pump and set_light_level. The HTTP handler creates a command and passes it to the invoker instead of directly calling the actuator. This keeps the code organised and allows us to check permissions, execute commands and save command history.)

Walk through the execute path: (1) consult State / allowed_commands, (2) if illegal → rejected, (3) if legal → decorated apply, update actuator_states, log success or failed. Why must a rejected command not change actuator state and not reach inner apply?
Note

Your Answer

(First, the application checks the current State and allowed_commands. If the command is not allowed, it is rejected and no changes are made. If it is allowed, the decorated actuator port executes the command. The actuator state is then updated and the result is saved in command_log as success or failed.)

Distinguish rejected vs failed vs success in command_log. Give one greenhouse example of each. Why is “illegal in this state” not the same as “policy or adapter error after the command was accepted”?
Note

Your Answer

(Rejected: The command is not allowed in the current state. Example: trying to start a pump when the current state does not allow it.
Failed: The command was accepted but an error happened during execution. Example: the pump exceeds its maximum allowed running time)
Success: The command was executed successfully

Why is command_log a different table from Phase 9 actuator_execution_log? What concern does each log record (operator intent vs policy/adapter attempt)?
Note

Your Answer

(command_log records the operator's requests and their results, such as starting or stopping a pump. actuator_execution_log records the actual execution attempts made by the actuator adapter and its decorators.)

C. Compare, contrast, and scenarios
Contrast Command with Strategy. Strategy is an interchangeable algorithm (decide / quote). Command is a side-effectful request with history. How do they cooperate in this app (Phase 6 recommends; Phase 10 executes)?
Note

Your Answer

(Strategy is used to choose an algorithm or decide how something should be calculated. Command represents an action that needs to be executed and recorded.)

Contrast Command with State. Who triggers the action, and who decides whether it is legal? Why must commands not bypass state guards?
Note

Your Answer

(Command triggers the action by calling execute(). State decides whether the action is allowed in the current situation. Commands must not bypass State because this could allow illegal actions, such as starting an actuator when the current state does not permit it.)

The controls UI should disable actions that are not in allowed_commands. Why must the backend still reject illegal commands even if the UI is correct? What happens if a classmate’s command calls the raw adapter and skips State and Decorator?
Note

Your Answer

(The backend must always check commands because users can bypass the UI or send requests directly to the API. The backend provides the actual protection.
If a command calls the raw adapter and skips State and Decorator, it can perform illegal actions, bypass safety checks and fail to create the correct execution logs. This makes the system less safe and reliable.)
