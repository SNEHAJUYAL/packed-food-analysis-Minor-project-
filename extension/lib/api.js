// Calls to the project's own backend. credentials: "omit" means no cookies of any site are sent, and
// no retailer headers or session data are ever forwarded.

import { OFFLINE_POLICY, POLICY_TTL_MS } from "./policy.js";

export const DEFAULT_BACKEND = "http://localhost:8000";

export async function settings() {
  const s = await chrome.storage.local.get({ backend: DEFAULT_BACKEND, place: "" });
  return { backend: s.backend.replace(/\/+$/, ""), place: s.place };
}

async function call(path, init = {}) {
  const { backend } = await settings();
  const res = await fetch(backend + path, {
    ...init,
    credentials: "omit",
    cache: "no-store",
    headers: init.body ? { "Content-Type": "application/json" } : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { /* empty or non-JSON body */ }
  if (!res.ok) {
    const msg = data?.detail?.message || `The analysis service answered ${res.status}.`;
    const err = new Error(msg);
    err.code = data?.detail?.code;
    err.status = res.status;
    throw err;
  }
  return data;
}

export async function sitePolicy() {
  const { cached } = await chrome.storage.local.get({ cached: null });
  if (cached && Date.now() - cached.at < POLICY_TTL_MS) return cached.policy;
  try {
    const policy = await call("/api/extension/site-policy");
    await chrome.storage.local.set({ cached: { at: Date.now(), policy } });
    return policy;
  } catch {
    return OFFLINE_POLICY;
  }
}

export function sendObservation(body) {
  return call("/api/extension/observations", { method: "POST", body: JSON.stringify(body) });
}
