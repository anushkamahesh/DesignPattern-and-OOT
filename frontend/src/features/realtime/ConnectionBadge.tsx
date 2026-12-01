import { useRealtimeStatus } from "../../services/realtime";

export default function ConnectionBadge() {
  const status = useRealtimeStatus();
  return (
    <div
      className="flex items-center space-x-2 text-sm font-medium bg-slate-800 px-3 py-1 rounded-full border border-slate-700"
      title="Live updates over the dashboard WebSocket"
    >
      <span>Live:</span>
      {status === "connected" && (
        <span className="flex items-center text-emerald-400">
          <span className="w-2 h-2 rounded-full bg-emerald-400 mr-1.5" /> Connected
        </span>
      )}
      {status === "connecting" && (
        <span className="flex items-center text-amber-400">
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse mr-1.5" /> Connecting...
        </span>
      )}
      {status === "down" && (
        <span className="flex items-center text-rose-400">
          <span className="w-2 h-2 rounded-full bg-rose-400 mr-1.5" /> Down (polling)
        </span>
      )}
    </div>
  );
}