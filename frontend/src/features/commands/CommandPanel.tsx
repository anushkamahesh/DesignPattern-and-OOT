import { useCallback, useEffect, useState } from "react";
import { listActuators } from "../actuators/actuatorsApi";
import type { Actuator } from "../actuators/actuatorsApi";
import { listCommands, sendCommand } from "./commandsApi";
import type { CommandRow } from "./commandsApi";

const errMsg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

const STATE_BADGE: Record<string, string> = {
  off: "bg-gray-200 text-gray-800",
  idle: "bg-green-100 text-green-800",
  running: "bg-blue-100 text-blue-800",
  error: "bg-red-100 text-red-800",
  maintenance: "bg-amber-100 text-amber-800",
};

const STATUS_BADGE: Record<string, string> = {
  success: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800",
  rejected: "bg-amber-100 text-amber-800",
};

const btn =
  "rounded border border-gray-300 px-3 py-1 text-sm font-medium text-gray-700 disabled:cursor-not-allowed disabled:opacity-40";

function ActuatorControls({
  actuator,
  busy,
  onSend,
}: {
  actuator: Actuator;
  busy: boolean;
  onSend: (type: string, payload: Record<string, unknown>) => void;
}) {
  const [level, setLevel] = useState("1");
  const [levelError, setLevelError] = useState<string | null>(null);

  // Which commands are legal comes from the API (allowed_commands); the rules live in the backend.
  const can = (c: string) => actuator.allowed_commands.includes(c);
  const title = (c: string, label: string) =>
    can(c)
      ? label
      : `Not allowed while ${actuator.state}. Allowed: ${actuator.allowed_commands.join(", ") || "none"}.`;

  function sendLevel() {
    const n = Number(level);
    if (level.trim() === "" || Number.isNaN(n) || n < 0 || n > 1) {
      setLevelError("Level must be a number between 0 and 1.");
      return;
    }
    setLevelError(null);
    onSend("set_light_level", { level: n });
  }

  return (
    <div className="mt-2 space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          className={btn}
          disabled={busy || !can("start_pump")}
          title={title("start_pump", "Start the pump")}
          onClick={() => onSend("start_pump", {})}
        >
          Start pump
        </button>
        <button
          type="button"
          className={btn}
          disabled={busy || !can("stop_pump")}
          title={title("stop_pump", "Stop the pump")}
          onClick={() => onSend("stop_pump", {})}
        >
          Stop pump
        </button>
        <label className="ml-2 text-xs text-gray-600">
          Level (0-1)
          <input
            className="ml-1 w-16 rounded border border-gray-300 px-2 py-1 text-sm"
            value={level}
            inputMode="decimal"
            onChange={(e) => setLevel(e.target.value)}
          />
        </label>
        <button
          type="button"
          className={btn}
          disabled={busy || !can("set_light_level")}
          title={title("set_light_level", "Set the light level")}
          onClick={sendLevel}
        >
          Set light level
        </button>
      </div>
      {levelError && <p role="alert" className="text-xs text-red-700">{levelError}</p>}
    </div>
  );
}

export default function CommandPanel() {
  const [actuators, setActuators] = useState<Actuator[]>([]);
  const [history, setHistory] = useState<CommandRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [acts, cmds] = await Promise.all([listActuators(), listCommands(50)]);
      setActuators(acts);
      setHistory(cmds);
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const nameOf = (id: string) => {
    const a = actuators.find((x) => x.id === id);
    return a ? a.display_name ?? a.device_type : id.slice(0, 8);
  };

  async function handleSend(actuator: Actuator, type: string, payload: Record<string, unknown>) {
    setBusyId(actuator.id);
    setError(null);
    setSuccess(null);
    const name = actuator.display_name ?? actuator.device_type;
    try {
      const row = await sendCommand(type, actuator.id, payload);
      if (row.status === "success") setSuccess(`${type} on ${name}: success.`);
      else if (row.status === "failed") setError(`${type} on ${name} failed: ${row.error_message ?? "unknown error"}`);
      else setError(`${type} on ${name} was rejected: ${row.error_message ?? ""}`);
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setBusyId(null);
      await load(); // reload the actuators (state, allowed commands) and the history
    }
  }

  return (
    <section className="space-y-4 rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">Controls</h2>
        <button type="button" className={btn} onClick={() => void load()}>
          Refresh
        </button>
      </div>
      <p className="text-xs text-gray-600">
        A button is enabled only when its command is in the actuator&apos;s{" "}
        <span className="font-medium">allowed_commands</span> for its current state. Every attempt is written to
        the command history below as success, failed or rejected.
      </p>

      {error && <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-700">{error}</p>}
      {success && <p role="status" className="rounded bg-green-50 p-2 text-sm text-green-700">{success}</p>}
      {loading && <p className="text-sm text-gray-500">Loading controls...</p>}
      {!loading && actuators.length === 0 && <p className="text-sm text-gray-500">No actuators yet.</p>}

      <ul className="space-y-3">
        {actuators.map((a) => (
          <li key={a.id} className="rounded border border-gray-200 p-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="font-medium text-gray-900">{a.display_name ?? a.device_type}</p>
                <p className="text-xs text-gray-500">
                  {a.device_type} &middot; allowed: {a.allowed_commands.join(", ") || "none"}
                </p>
              </div>
              <span className={`rounded px-2 py-0.5 text-xs font-medium ${STATE_BADGE[a.state] ?? "bg-gray-100 text-gray-700"}`}>
                {a.state}
              </span>
            </div>
            <ActuatorControls
              actuator={a}
              busy={busyId === a.id}
              onSend={(type, payload) => void handleSend(a, type, payload)}
            />
          </li>
        ))}
      </ul>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-gray-700">Command history (newest first)</h3>
        {!loading && history.length === 0 ? (
          <p className="text-sm text-gray-500">No commands yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-gray-200 text-xs uppercase tracking-wide text-gray-500">
                  <th className="py-1 pr-3">Time</th>
                  <th className="py-1 pr-3">Actuator</th>
                  <th className="py-1 pr-3">Command</th>
                  <th className="py-1 pr-3">Payload</th>
                  <th className="py-1 pr-3">Status</th>
                  <th className="py-1">Message</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id} className="border-b border-gray-100 align-top">
                    <td className="py-1 pr-3 text-xs text-gray-600">{new Date(h.created_at).toLocaleString()}</td>
                    <td className="py-1 pr-3">{nameOf(h.device_id)}</td>
                    <td className="py-1 pr-3 font-mono text-xs">{h.command_type}</td>
                    <td className="py-1 pr-3 font-mono text-xs text-gray-600">
                      {Object.keys(h.payload ?? {}).length ? JSON.stringify(h.payload) : "-"}
                    </td>
                    <td className="py-1 pr-3">
                      <span className={`rounded px-2 py-0.5 text-xs font-medium ${STATUS_BADGE[h.status] ?? "bg-gray-100 text-gray-700"}`}>
                        {h.status}
                      </span>
                    </td>
                    <td className="py-1 text-xs text-gray-700">{h.error_message ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}