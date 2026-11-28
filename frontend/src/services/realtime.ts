export type RealtimeEvent = { type: string; payload: unknown };

export type RealtimeHandler = (event: RealtimeEvent) => void;

// Phase 11 stub. Phase 12 replaces the body with the dashboard WebSocket, so the
// event feed gets pushed events instead of polling. Nothing is delivered yet, and the
// returned function unsubscribes.
export function subscribeRealtime(_handler: RealtimeHandler): () => void {
  return () => {};
}