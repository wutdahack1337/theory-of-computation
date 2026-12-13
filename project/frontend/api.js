/** Client gọi REST API từ backend FastAPI tách biệt. */

const host = typeof window !== "undefined" && window.location?.hostname ? window.location.hostname : "127.0.0.1";
export const API_BASE = typeof window !== "undefined" && window.__API_BASE__ ? window.__API_BASE__ : `http://${host}:8000`;

export function extractErrorMessage(data, status) {
  const d = data?.detail;
  if (Array.isArray(d)) {
    const msgs = d.map((i) => i?.msg || JSON.stringify(i)).filter(Boolean);
    if (msgs.length) return msgs.join("; ");
  } else if (typeof d === "string" && d.trim()) return d;
  return `Lỗi HTTP ${status}`;
}

async function req(path, method = "GET", body) {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(extractErrorMessage(data, res.status));
  return data;
}

export const fetchState = () => req("/api/state");
export const fetchTable = () => req("/api/table");
export const fetchScenarios = () => req("/api/scenarios");
export const postStep = (symbol) => req("/api/step", "POST", { symbol });
export const postRunSequence = (symbols, reset_first = true, dry_run = false) =>
  req("/api/run-sequence", "POST", { symbols, reset_first, dry_run });
export const postReset = (factory_reset = false) => req("/api/reset", "POST", { factory_reset });
export const postClearLog = () => req("/api/clear-log", "POST");
export const putConfig = (config) => req("/api/config", "PUT", config);
export const postRestock = (code, amount) => req("/api/restock", "POST", { code, amount });
export const postLoadScenario = (id) => req(`/api/scenarios/${encodeURIComponent(id)}/load`, "POST");
