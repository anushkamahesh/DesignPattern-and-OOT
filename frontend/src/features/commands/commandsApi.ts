const BASE: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export interface CommandRow {
  id: string;
  command_type: string;
  device_id: string;
  payload: Record<string, unknown>;
  status: string; // "success" | "failed" | "rejected"
  error_message: string | null;
  created_at: string;
}

async function detailOf(res: Response): Promise<string> {
  let message = `Request failed (${res.status})`;
  try {
    const body = await res.json();
    if (typeof body.detail === "string") message = body.detail;
    else if (Array.isArray(body.detail)) {
      message = body.detail.map((d: { msg?: string }) => d.msg ?? "invalid value").join("; ");
    }
  } catch {
    /* keep default message */
  }
  return message;
}

// 200 (success or failed) and 409 (rejected) both carry a command_log row.
export async function sendCommand(
  commandType: string,
  deviceId: string,
  payload: Record<string, unknown> = {},
): Promise<CommandRow> {
  const res = await fetch(`${BASE}/api/commands`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command_type: commandType, device_id: deviceId, payload }),
  });
  if (res.ok || res.status === 409) return (await res.json()) as CommandRow;
  throw new ApiError(res.status, await detailOf(res));
}

export async function listCommands(limit = 50): Promise<CommandRow[]> {
  const res = await fetch(`${BASE}/api/commands?limit=${limit}`);
  if (!res.ok) throw new ApiError(res.status, await detailOf(res));
  return (await res.json()) as CommandRow[];
}