export const sportNames = { bodybuilding: "بدنسازی", boxing: "بوکس", mma: "ام‌ام‌ای" };
export type Sport = keyof typeof sportNames;
export type Lesson = {
  id: string;
  title: string;
  sport: Sport;
  version: number;
  movement: { code: string; title: string };
};
export type LessonPage = { items: Lesson[]; next: string | null };

const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const id = (value: unknown): value is string =>
  typeof value === "string" && /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(value);
const text = (value: unknown): value is string => typeof value === "string" && !!value.trim();
const sport = (value: unknown): value is Lesson["sport"] =>
  typeof value === "string" && Object.hasOwn(sportNames, value);

export function parseLessonPage(body: unknown): LessonPage | null {
  if (
    !record(body) ||
    body.api_version !== 1 ||
    "error" in body ||
    !id(body.request_id) ||
    !text(body.server_time) ||
    !body.server_time.endsWith("Z") ||
    !Number.isFinite(Date.parse(body.server_time)) ||
    !Array.isArray(body.data) ||
    !record(body.page)
  )
    return null;

  const { limit, next_cursor: next } = body.page;
  if (
    typeof limit !== "number" ||
    !Number.isInteger(limit) ||
    limit < 1 ||
    limit > 50 ||
    body.data.length > limit ||
    (next !== null && (!text(next) || next.length > 128 || body.data.length === 0))
  )
    return null;

  const items: Lesson[] = [];
  const seen = new Set<string>();
  for (const row of body.data) {
    if (
      !record(row) ||
      !id(row.id) ||
      seen.has(row.id) ||
      !id(row.lesson_id) ||
      !text(row.title) ||
      !sport(row.sport) ||
      typeof row.version !== "number" ||
      !Number.isSafeInteger(row.version) ||
      row.version < 1 ||
      !record(row.movement) ||
      !id(row.movement.id) ||
      !text(row.movement.title) ||
      !text(row.movement.code)
    )
      return null;
    seen.add(row.id);
    items.push({
      id: row.id,
      title: row.title,
      sport: row.sport,
      version: row.version,
      movement: { code: row.movement.code, title: row.movement.title },
    });
  }
  return { items, next };
}

export async function loadLessons(
  cursor: string | null,
  signal: AbortSignal,
  request: typeof fetch = fetch,
): Promise<LessonPage | null> {
  const params = new URLSearchParams({ limit: "2" });
  if (cursor !== null) params.set("cursor", cursor);
  try {
    const response = await request(`/api/v1/samples/lessons/?${params}`, {
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
    });
    const mime = response.headers.get("content-type")?.split(";", 1)[0]?.trim().toLowerCase();
    if (response.status !== 200 || mime !== "application/json") return null;
    return parseLessonPage(await response.json());
  } catch {
    return null;
  }
}
