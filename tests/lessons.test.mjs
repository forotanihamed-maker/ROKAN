import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { loadLessons, parseLessonPage } from "../packages/ui/lessons.ts";

const examples = JSON.parse(readFileSync(new URL("../backend/contracts/v1/examples.json", import.meta.url), "utf8"));
const { lessons } = examples;
const [first] = lessons.data;

test("shared lesson sample works for both React clients with additive fields", () => {
  const page = parseLessonPage({ ...lessons, future: true });
  assert.deepEqual(page.items.map(row => row.sport), ["bodybuilding", "boxing", "mma"]);
  assert.equal(page.items[0].id, first.id);
  assert.equal(page.next, null);
  assert.deepEqual(parseLessonPage({ ...lessons, data: [] }), {items: [], next: null});
});

test("rejects malformed, unsupported and ambiguous pages", () => {
  for (const input of [
    examples.error, null, [], { ...lessons, api_version: 2 },
    { ...lessons, request_id: "bad" }, { ...lessons, server_time: "bad" },
    { ...lessons, page: { limit: 1 } }, { ...lessons, data: [first, first] },
    { ...lessons, data: [{ ...first, sport: "constructor" }] },
    { ...lessons, data: [{ ...first, version: 0 }] },
    { ...lessons, data: [{ ...first, movement: null }] },
    { ...lessons, error: examples.error.error },
  ]) assert.equal(parseLessonPage(input), null);
});

test("fetches a page with encoded cursor and no credentials", async () => {
  const page = await loadLessons("a&b", new AbortController().signal, async (url, init) => {
    assert.equal(url, "/api/v1/samples/lessons/?limit=2&cursor=a%26b");
    assert.equal(init.redirect, "error");
    assert.equal(init.credentials, "omit");
    return Response.json({ ...lessons, data: [first], page: {limit: 2, next_cursor: "more"} });
  });
  assert.equal(page.next, "more");
  assert.equal(page.items[0].title, first.title);
});

test("HTTP errors, non-JSON and network failures never replace a valid page", async () => {
  for (const response of [
    () => Response.json(examples.error, { status: 400 }),
    () => new Response("<html>"),
    () => Promise.reject(new Error("offline")),
  ]) assert.equal(await loadLessons(null, new AbortController().signal, response), null);
});
