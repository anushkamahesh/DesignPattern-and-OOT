import { useCallback, useEffect, useMemo, useState } from "react";
import { isRealtimeConnected, subscribeRealtime } from "../../services/realtime";
import { useZoneAssignments } from "../config/useZoneAssignments";
import { listAlerts } from "./alertsApi";
import type { Alert } from "./alertsApi";

// Temporary: the feed polls the alerts API. Phase 12 replaces this with a WebSocket push.
const POLL_MS = 5000;

const SEVERITY_BADGE: Record<string, string> = {
  info: "bg-blue-100 text-blue-800",
  warning: "bg-amber-100 text-amber-800",
  critical: "bg-red-100 text-red-800",
};

const errMsg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export default function EventFeed({ refreshKey = 0 }: { refreshKey?: number }) {
  const { groups } = useZoneAssignments(refreshKey);
  const [locationId, setLocationId] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const zonesOfLocation = useMemo(
    () => groups.find((g) => g.locationId === locationId)?.zones ?? [],
    [groups, locationId],
  );
  const zoneLabels = useMemo(() => {
    const map = new Map<string, string>();
    groups.forEach((g) => g.zones.forEach((z) => map.set(z.zoneId, z.label)));
    return map;
  }, [groups]);
  const locationNames = useMemo(() => new Map(groups.map((g) => [g.locationId, g.locationName])), [groups]);

  // Forget a location filter whose location was deleted.
  useEffect(() => {
    if (locationId && groups.length > 0 && !groups.some((g) => g.locationId === locationId)) {
      setLocationId("");
      setZoneId("");
    }
  }, [groups, locationId]);

  const load = useCallback(async () => {
    try {
      setAlerts(await listAlerts({ locationId: locationId || undefined, zoneId: zoneId || undefined }));
      setError(null);
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setLoading(false);
    }
  }, [locationId, zoneId]);

  useEffect(() => {
    setLoading(true);
    void load();
    const id = window.setInterval(() => { if (!isRealtimeConnected()) void load(); }, POLL_MS); // fallback poll: skipped while the socket is connected
    return () => window.clearInterval(id);
  }, [load]);

  // Phase 12: the WebSocket delivers events here and the poll above goes away.
  useEffect(() => subscribeRealtime((e) => { if (e.type === "alert.created") void load(); }), [load]);

  const scopeOf = (a: Alert) => {
    if (a.zone_id) return zoneLabels.get(a.zone_id) ?? "a zone";
    if (a.location_id) return locationNames.get(a.location_id) ?? "a location";
    return "unassigned device";
  };

  return (
    <section className="space-y-4 rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-lg font-semibold text-gray-900">Events</h2>
        <div className="flex flex-wrap items-end gap-2">
          <label className="text-xs text-gray-600">
            Location
            <select
              className="mt-1 block rounded border border-gray-300 px-2 py-1 text-sm"
              value={locationId}
              onChange={(e) => {
                setLocationId(e.target.value);
                setZoneId("");
              }}
            >
              <option value="">All locations</option>
              {groups.map((g) => (
                <option key={g.locationId} value={g.locationId}>
                  {g.locationName}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-gray-600">
            Zone
            <select
              className="mt-1 block rounded border border-gray-300 px-2 py-1 text-sm"
              value={zoneId}
              disabled={!locationId}
              onChange={(e) => setZoneId(e.target.value)}
            >
              <option value="">All zones</option>
              {zonesOfLocation.map((z) => (
                <option key={z.zoneId} value={z.zoneId}>
                  {z.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <p className="text-xs text-gray-500">
        Active alerts, newest first. New alerts arrive live over the WebSocket; the list refreshes every 5 seconds only while the socket is down.
      </p>

      {error && <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-700">{error}</p>}
      {loading && alerts.length === 0 && <p className="text-sm text-gray-500">Loading events...</p>}
      {!loading && !error && alerts.length === 0 && (
        <p className="text-sm text-gray-500">
          No alerts. A moisture reading below its zone&apos;s low threshold, a failed command, or an actuator
          entering error creates one.
        </p>
      )}

      <ul className="space-y-2">
        {alerts.map((a) => (
          <li key={a.id} className="rounded border border-gray-200 p-3 text-sm">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className={`rounded px-2 py-0.5 text-xs font-medium ${SEVERITY_BADGE[a.severity] ?? "bg-gray-100 text-gray-700"}`}>
                  {a.severity}
                </span>
                <span className="font-medium text-gray-900">{a.message}</span>
              </div>
              <span className="text-xs text-gray-500">{new Date(a.created_at).toLocaleString()}</span>
            </div>
            <p className="mt-1 text-xs text-gray-600">
              {a.event_type} &middot; {scopeOf(a)}
              {a.device_id ? ` \u00b7 device ${a.device_id.slice(0, 8)}` : ""}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}