import assert from "node:assert/strict";
import test from "node:test";
import { checkHealth } from "../packages/ui/health.ts";

test("probes only the same-origin ROKAN health endpoint", async () => {
  const result = await checkHealth(new AbortController().signal, async (path, init) => {
    assert.equal(path, "/api/health/");
    assert.equal(init.credentials, "omit");
    assert.equal(init.cache, "no-store");
    assert.equal(init.redirect, "error");
    assert.ok(init.signal instanceof AbortSignal);
    return Response.json({ service: "rokan", status: "ok" }, {
      headers: { "content-type": "Application/JSON; charset=utf-8" },
    });
  });
  assert.equal(result, "ready");
});

for (const [label, response] of [
  ["pending", () => Response.json({ service: "rokan", status: "ok" }, { status: 202 })],
  ["wrong MIME type", () => Response.json({ service: "rokan", status: "ok" }, {
    headers: { "content-type": "application/jsonp" },
  })],
  ["non-2xx response", () => Response.json({ service: "rokan", status: "ok" }, { status: 503 })],
  ["login page", () => new Response("<html></html>")],
  ["invalid JSON", () => new Response("{", { headers: { "content-type": "application/json" } })],
  ["wrong server", () => Response.json({ service: "other", status: "ok" })],
  ["failed service", () => Response.json({ service: "rokan", status: "error" })],
  ["network failure", () => Promise.reject(new TypeError("disconnected"))],
]) {
  test(label, async () => {
    assert.equal(await checkHealth(new AbortController().signal, response), "offline");
  });
}
