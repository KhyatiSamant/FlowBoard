const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function getTokens() {
  return {
    access: localStorage.getItem("fb_access"),
    refresh: localStorage.getItem("fb_refresh"),
    orgId: localStorage.getItem("fb_org_id"),
  };
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem("fb_access", access);
  localStorage.setItem("fb_refresh", refresh);
}

export function clearTokens() {
  localStorage.removeItem("fb_access");
  localStorage.removeItem("fb_refresh");
  localStorage.removeItem("fb_org_id");
}

async function refreshAccess(): Promise<string | null> {
  const { refresh } = getTokens();
  if (!refresh) return null;
  const res = await fetch(`${BASE_URL}/api/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearTokens();
    return null;
  }
  const data = await res.json();
  setTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

export async function api<T>(path: string, opts: RequestInit = {}, retry = true): Promise<T> {
  const { access, orgId } = getTokens();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(opts.headers as Record<string, string> | undefined),
  };
  if (access) headers["Authorization"] = `Bearer ${access}`;
  if (orgId) headers["X-Org-Id"] = orgId;

  const res = await fetch(`${BASE_URL}${path}`, { ...opts, headers });
  if (res.status === 401 && retry) {
    const next = await refreshAccess();
    if (next) return api<T>(path, opts, false);
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}
