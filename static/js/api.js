import { sitePath } from "./geography.js?v=20261117-1";

export async function fetchAssets(searchParams, { signal } = {}) {
  const response = await fetch(sitePath(`/api/assets.geojson?${searchParams.toString()}`), {
    headers: { Accept: "application/geo+json" },
    cache: "no-store",
    signal,
  });
  if (response.redirected && new URL(response.url).pathname === "/login/") {
    throw Object.assign(new Error("Sign in required"), { code: "login" });
  }
  if (!response.ok) {
    const error = new Error(`Asset request failed (${response.status})`);
    if (response.status === 429) error.code = "rate_limited";
    if (response.status === 503 && response.headers.get("content-type")?.includes("application/json")) {
      const body = await response.json().catch(() => null);
      if (body?.code === "maintenance") error.code = "maintenance";
    }
    throw error;
  }
  return response.json();
}
