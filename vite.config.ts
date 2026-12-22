import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { defineConfig, loadEnv } from "vite";

const root = fileURLToPath(new URL(".", import.meta.url));

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, root, "ROKAN_API_TARGET");
  const target = new URL(env.ROKAN_API_TARGET || "http://127.0.0.1:8000");
  if (
    !["127.0.0.1", "localhost", "[::1]"].includes(target.hostname) ||
    !["http:", "https:"].includes(target.protocol) ||
    target.username || target.password || target.pathname !== "/" ||
    target.search || target.hash
  ) {
    throw new Error("ROKAN_API_TARGET must be a local HTTP(S) origin");
  }

  return {
    envDir: root,
    server: {
      host: "127.0.0.1",
      fs: { allow: ["apps/web", "apps/admin", "apps/mobile/assets", "packages/ui", "node_modules"].map(dir => join(root, dir)) },
      proxy: {
        "^/api/health/$": { target: target.origin, changeOrigin: true },
        "^/api/v1/staff/(?:challenges|verify|me|logout|directory|audit|lessons|(?:access|lessons)/[a-f0-9-]{36})/$": {
          target: target.origin, changeOrigin: true,
        },
        "^/api/v1/admin/(?:accounts(?:/[a-f0-9-]{36}(?:/status)?)?|reports(?:/[a-f0-9-]{36}/resolve)?)/$": {
          target: target.origin, changeOrigin: true,
        },
        "^/api/v1/auth/(?:challenges|verify|logout|sessions(?:/[a-f0-9-]{36}/revoke)?)/$": {
          target: target.origin, changeOrigin: true,
        },
        "^/api/v1/me(?:/(?:fitness(?:/save)?|settings(?:/save)?|privacy(?:/save)?|deletion/(?:challenge|confirm)|reports(?:/create)?))?/$": {
          target: target.origin, changeOrigin: true,
        },
        "^/api/v1/samples/lessons/(?:\\?|$)": { target: target.origin, changeOrigin: true },
      },
    },
  };
});
