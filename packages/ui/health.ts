export type Connection = "checking" | "ready" | "offline";

export async function checkHealth(
  signal: AbortSignal,
  request: typeof fetch = fetch,
): Promise<Exclude<Connection, "checking">> {
  try {
    const response = await request("/api/health/", {
      method: "GET",
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    });
    const mime = response.headers.get("content-type")?.split(";", 1)[0]?.trim().toLowerCase();
    if (response.status !== 200 || mime !== "application/json") {
      return "offline";
    }
    const body: unknown = await response.json();
    return body !== null && typeof body === "object" &&
      "service" in body && body.service === "rokan" &&
      "status" in body && body.status === "ok" ? "ready" : "offline";
  } catch {
    return "offline";
  }
}
