import { useEffect, useState } from "react";
import { initialCatalog, fetchCatalog, type Catalog } from "./catalog.ts";
import { checkHealth, type Connection } from "./health.ts";

export function useCatalog() {
  const [catalog, setCatalog] = useState<Catalog>(initialCatalog);
  useEffect(() => {
    if (catalog.status !== "loading") return;
    const controller = new AbortController();
    fetchCatalog(catalog, controller.signal).then((result) => {
      if (!controller.signal.aborted) setCatalog(result);
    });
    return () => controller.abort();
  }, [catalog]);
  return {
    ...catalog,
    retry: () =>
      setCatalog((current) => {
        if (current.status === "loading") return current;
        if (current.status === "ready" || current.items.length >= 20) return initialCatalog;
        return { ...current, status: "loading" };
      }),
  };
}

export function useHealth() {
  const [state, setState] = useState<Connection>("checking");
  useEffect(() => {
    if (state !== "checking") return;
    const controller = new AbortController();
    checkHealth(controller.signal).then((result) => {
      if (!controller.signal.aborted) setState(result);
    });
    return () => controller.abort();
  }, [state]);
  return { state, check: () => setState("checking") };
}
