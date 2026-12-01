// One place for the API address. VITE_API_BASE_URL is preferred; VITE_API_URL still works.
const raw = (import.meta.env.VITE_API_BASE_URL ?? import.meta.env.VITE_API_URL ?? "http://localhost:8000") as string;

export const API_BASE: string = raw.replace(/\/+$/, "");

// ws:// or wss:// on the same host, path /api/ws (the dashboard channel).
export const WS_URL: string = `${API_BASE.replace(/^http/i, "ws")}/api/ws`;