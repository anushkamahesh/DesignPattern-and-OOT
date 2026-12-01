import { useEffect, useState } from "react";
import { WS_URL } from "./config";

export type RealtimeEvent = { type: string; payload: unknown };
export type RealtimeHandler = (event: RealtimeEvent) => void;
export type ConnectionStatus = "connected" | "connecting" | "down";

// One WebSocket for the whole page. The server pushes {"type", "payload"} frames from its
// event bus. While it is connected the cards and the feed follow the frames; while it is
// down they fall back to the polling they had before.
const handlers = new Set<RealtimeHandler>();
const statusListeners = new Set<(status: ConnectionStatus) => void>();
let socket: WebSocket | null = null;
let status: ConnectionStatus = "down";
let attempts = 0;
let reconnectTimer: number | undefined;

function setStatus(next: ConnectionStatus) {
  if (status === next) return;
  status = next;
  statusListeners.forEach((listener) => listener(next));
}

function scheduleReconnect() {
  if (reconnectTimer !== undefined) return;
  const delay = Math.min(1000 * 2 ** attempts, 10000); // 1s, 2s, 4s ... capped at 10s
  attempts += 1;
  reconnectTimer = window.setTimeout(() => {
    reconnectTimer = undefined;
    open();
  }, delay);
}

function open() {
  if (socket) return;
  let ws: WebSocket;
  try {
    ws = new WebSocket(WS_URL);
  } catch {
    setStatus("down");
    scheduleReconnect();
    return;
  }
  socket = ws;
  ws.onopen = () => {
    attempts = 0;
    setStatus("connected");
  };
  ws.onmessage = (message) => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(String(message.data));
    } catch {
      return;
    }
    if (!parsed || typeof parsed !== "object") return;
    const { type, payload } = parsed as { type?: unknown; payload?: unknown };
    if (typeof type !== "string") return;
    handlers.forEach((handler) => {
      try {
        handler({ type, payload });
      } catch {
        /* one broken listener must not stop the others */
      }
    });
  };
  ws.onclose = () => {
    if (socket === ws) socket = null;
    setStatus("down");
    scheduleReconnect();
  };
  ws.onerror = () => ws.close();
}

function ensureOpen() {
  if (!socket && reconnectTimer === undefined) {
    setStatus("connecting");
    open();
  }
}

export function subscribeRealtime(onEvent: RealtimeHandler): () => void {
  handlers.add(onEvent);
  ensureOpen();
  return () => {
    handlers.delete(onEvent);
  };
}

export function isRealtimeConnected(): boolean {
  return status === "connected";
}

export function useRealtimeStatus(): ConnectionStatus {
  const [current, setCurrent] = useState<ConnectionStatus>(status);
  useEffect(() => {
    statusListeners.add(setCurrent);
    ensureOpen();
    setCurrent(status);
    return () => {
      statusListeners.delete(setCurrent);
    };
  }, []);
  return current;
}