import assert from "node:assert/strict";
import { readFile, readdir, writeFile } from "node:fs/promises";
import { build } from "vite";
import { parseLessonPage } from "../packages/ui/lessons.ts";

const examples = JSON.parse(await readFile("backend/contracts/v1/examples.json", "utf8"));
const sample = parseLessonPage(examples.lessons);
assert.ok(sample && !sample.next && sample.items.length > 0, "Invalid preview lessons");

const output = "apps/web/dist-pages";
for (const app of ["web", "admin"]) {
  const admin = app === "admin";
  // Build the athlete site first so that the nested admin preview is never removed by the parent build.
  await build({
    root: `apps/${app}`,
    configFile: "vite.config.ts",
    mode: "pages",
    base: "./",
    publicDir: false,
    define: admin ? { __ROKAN_DEMO_LESSONS__: JSON.stringify(sample.items) } : {},
    build: {
      outDir: admin ? "../web/dist-pages/admin" : "dist-pages",
      emptyOutDir: !admin,
      sourcemap: false,
    },
  });

  const site = admin ? `${output}/admin` : output;
  const html = await readFile(`${site}/index.html`, "utf8");
  assert.match(html, /src="\.\/assets\/[^"]+\.js"/);
  assert.match(html, /href="\.\/assets\/[^"]+\.css"/);
  for (const file of await readdir(`${site}/assets`)) {
    if (!file.endsWith(".js") && !file.endsWith(".css")) continue;
    const content = await readFile(`${site}/assets/${file}`, "utf8");
    assert.doesNotMatch(content, /\/api\/|localhost|127\.0\.0\.1|sourceMappingURL|["'(]\/assets\//, file);
  }
}
await writeFile(`${output}/.nojekyll`, "");
