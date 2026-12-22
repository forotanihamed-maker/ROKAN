import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { fetchCatalog, initialCatalog } from "../packages/ui/catalog.ts";
import { dateFa, digits, normalize, numberFa, toman, weekFa } from "../packages/ui/format.ts";
import { parseLessonPage } from "../packages/ui/lessons.ts";

const json = (file) => JSON.parse(readFileSync(new URL(file, import.meta.url), "utf8"));
const { lessons } = json("../backend/contracts/v1/examples.json");
const { guides, arena } = json("../apps/mobile/assets/practice.fa.json");
const rows = parseLessonPage(lessons).items;

test("both clients share the three guide codes and separate duel scoring units", () => {
  assert.equal(guides.length, 3);
  for (const row of rows) {
    const guide = guides.find((g) => g.sport === row.sport && g.code === row.movement.code);
    assert.equal(guide.title, row.title);
    assert.ok(guide.steps.length && guide.steps.every(([name, body]) => name && body));
  }
  assert.equal(new Set(arena.map((m) => m.title)).size, 8);
  assert.deepEqual(
    arena.filter((m) => m.timed).map((m) => m.title),
    ["پلانک ساعد"],
  );
  assert.ok(arena.every((m) => m.view && m.rule));
});

test("Persian digits, display units and search handle mixed keyboards without changing source values", () => {
  assert.equal(digits("8۴٣۲"), "۸۴۳۲");
  assert.equal(numberFa(2345.5), "۲٬۳۴۵٫۵");
  assert.equal(toman(2500000), "۲۵۰٬۰۰۰ تومان");
  assert.equal(toman(-31), "−۳٫۱ تومان");
  assert.throws(() => toman(1.5), RangeError);
  assert.equal(normalize(" جَب "), "جب");
  assert.equal(normalize("بدن‌سازي"), normalize("بدنسازی"));
});

test("the seven-day picker uses a Saturday start and Tehran midnight at Nowruz", () => {
  const midnight = new Date("2026-03-20T20:30:00Z");
  assert.match(dateFa(new Date(+midnight - 1)), /۲۹ اسفند ۱۴۰۴/);
  assert.match(dateFa(midnight), /۱ فروردین ۱۴۰۵/);
  const week = weekFa(midnight);
  assert.equal(week.today, 0);
  assert.deepEqual(
    week.days.map((x) => x.day),
    ["۱", "۲", "۳", "۴", "۵", "۶", "۷"],
  );
});

test("a failed second page retains the first two lessons and retries that same cursor", async () => {
  const signal = new AbortController().signal;
  const cursors = [];
  const read = async (cursor) => {
    cursors.push(cursor);
    if (cursor === null) return { items: rows.slice(0, 2), next: "more" };
    return cursors.length === 2 ? null : { items: rows.slice(2), next: null };
  };
  const partial = await fetchCatalog(initialCatalog, signal, read);
  assert.equal(partial.status, "error");
  assert.deepEqual(partial.items, rows.slice(0, 2));
  const result = await fetchCatalog(partial, signal, read);
  assert.equal(result.status, "ready");
  assert.deepEqual(result.items, rows);
  assert.deepEqual(cursors, [null, "more", "more"]);
});

test("stop on duplicate rows, recurring cursors or cancellation and distinguish an empty success", async () => {
  const controller = new AbortController();
  const read = (data) =>
    fetchCatalog(initialCatalog, controller.signal, async (cursor) =>
      cursor ? data : { items: [rows[0]], next: "again" },
    );
  for (const data of [
    { items: [rows[0]], next: null },
    { items: [rows[1]], next: "again" },
  ]) {
    const result = await read(data);
    assert.equal(result.status, "error");
    assert.deepEqual(result.items, [rows[0]]);
  }
  const empty = await fetchCatalog(initialCatalog, controller.signal, async () => ({ items: [], next: null }));
  assert.equal(empty.status, "ready");
  assert.deepEqual(empty.items, []);
  controller.abort();
  assert.equal(
    (await fetchCatalog(initialCatalog, controller.signal, async () => assert.fail())).status,
    "error",
  );
});
