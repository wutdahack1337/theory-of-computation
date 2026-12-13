/**
 * Client gọi REST API từ backend FastAPI tách biệt.
 */

const defaultHost =
  typeof window !== "undefined" && window.location && window.location.hostname
    ? window.location.hostname
    : "127.0.0.1";

export const API_BASE =
  typeof window !== "undefined" && window.__API_BASE__
    ? window.__API_BASE__
    : `http://${defaultHost}:8000`;

export function extractErrorMessage(data, status) {
  const detail = data?.detail;
  if (Array.isArray(detail)) {
    const msgs = detail.map((item) => item?.msg || JSON.stringify(item)).filter(Boolean);
    if (msgs.length > 0) return msgs.join("; ");
  } else if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  return `Lỗi HTTP ${status}`;
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractErrorMessage(data, res.status));
  }
  return data;
}

export function fetchState() {
  return request("/api/state");
}

export function postStep(symbol) {
  return request("/api/step", {
    method: "POST",
    body: JSON.stringify({ symbol }),
  });
}

export function postRunSequence(symbols, resetFirst = true, dryRun = false) {
  return request("/api/run-sequence", {
    method: "POST",
    body: JSON.stringify({
      symbols,
      reset_first: resetFirst,
      dry_run: dryRun,
    }),
  });
}

export function postReset(factoryReset = false) {
  return request("/api/reset", {
    method: "POST",
    body: JSON.stringify({ factory_reset: factoryReset }),
  });
}

export function postClearLog() {
  return request("/api/clear-log", { method: "POST" });
}

export function fetchTable() {
  return request("/api/table");
}

export function putConfig(config) {
  return request("/api/config", {
    method: "PUT",
    body: JSON.stringify(config),
  });
}

export function postRestock(code, amount) {
  return request("/api/restock", {
    method: "POST",
    body: JSON.stringify({ code, amount }),
  });
}

export function fetchScenarios() {
  return request("/api/scenarios");
}

export function postLoadScenario(scenarioId) {
  return request(`/api/scenarios/${encodeURIComponent(scenarioId)}/load`, {
    method: "POST",
  });
}
