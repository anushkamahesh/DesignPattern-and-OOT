const BASE: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export interface Alert {
  id: string;
  location_id: string | null;
  zone_id: string | null;
  device_id: string | null;
  severity: string; // "info" | "warning" | "critical"
  message: string;
  event_type: string;
  status: string;
  created_at: string;
}

export interface AlertFilters {
  locationId?: string;
  zoneId?: string;
  limit?: number;
}

export async function listAlerts(filters: AlertFilters = {}): Promise<Alert[]> {
  const params = new URLSearchParams({ status: "active", limit: String(filters.limit ?? 50) });
  if (filters.locationId) params.set("location_id", filters.locationId);
  if (filters.zoneId) params.set("zone_id", filters.zoneId);
  const res = await fetch(`${BASE}/api/alerts?${params.toString()}`);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      /* keep default message */
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as Alert[];
}