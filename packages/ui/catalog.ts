import { loadLessons, type Lesson } from "./lessons.ts";

export type Catalog = {
  items: Lesson[];
  status: "loading" | "ready" | "error";
  pending: string | null;
};

export const initialCatalog: Catalog = { items: [], status: "loading", pending: null };

// The public sample feed is small. Stop if a cursor repeats, or the server
// goes past ten pages. Retry only the failed page, retaining accepted rows.
export async function fetchCatalog(
  previous: Catalog,
  signal: AbortSignal,
  read = loadLessons,
): Promise<Catalog> {
  let items = previous.items;
  let pending = previous.pending;
  const seen = new Set<string | null>();
  while (!signal.aborted && seen.size < 10 && items.length < 20) {
    seen.add(pending);
    const page = await read(pending, signal);
    if (
      !page ||
      signal.aborted ||
      (page.next && seen.has(page.next)) ||
      page.items.some((item) => items.some((old) => old.id === item.id)) ||
      items.length + page.items.length > 20
    )
      break;
    items = [...items, ...page.items];
    pending = page.next;
    if (pending === null) return { items, status: "ready", pending: null };
  }
  return { items, status: "error", pending };
}
