import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import config from "../vite.config.ts";

test("the development proxy reaches every account API in OpenAPI and stays limited to intended paths", () => {
  const spec = JSON.parse(readFileSync(new URL("../backend/contracts/v1/openapi.json", import.meta.url), "utf8"));
  const proxy = config({ command: "serve", mode: "development" }).server.proxy;
  const patterns = Object.keys(proxy).map((source) => new RegExp(source));
  const forwarded = (path) => patterns.some((pattern) => pattern.test(path));
  const paths = Object.keys(spec.paths).filter((path) => /^\/api\/v1\/(auth|me|staff|admin)\//.test(path));
  assert.ok(paths.length > 20);
  for (const path of paths) {
    const example = path.replace(/\{[a-z_]+\}/g, "0fe18699-5041-4727-9e90-d5fdbee160d2");
    assert.ok(forwarded(example), `Unreachable route ${path}`);
  }
  for (const path of ["/admin/", "/api/v1/admin/export/", "/api/v1/me/settings/save/?as=other", "/api/v1/auth/sessions/not-an-id/revoke/"]) {
    assert.equal(forwarded(path), false);
  }
});
