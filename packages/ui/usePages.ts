import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

// Hash routes keep direct links usable in the static HTTPS builds too.
export function usePages(root: string) {
  const read = () => location.hash.slice(1) || root;
  const [path, setPath] = useState(read);
  const prior = useRef(path);
  const restore = useRef<{ y: number; focus?: string } | null>(null);
  useEffect(() => {
    const previous = history.scrollRestoration;
    history.scrollRestoration = "manual";
    const pop = () => {
      restore.current = history.state?.position ?? null;
      setPath(location.hash.slice(1) || root);
    };
    window.addEventListener("popstate", pop);
    return () => {
      history.scrollRestoration = previous;
      window.removeEventListener("popstate", pop);
    };
  }, [root]);

  useLayoutEffect(() => {
    if (prior.current === path) return;
    prior.current = path;
    const target = restore.current;
    restore.current = null;
    const focus = target?.focus && document.getElementById(target.focus);
    (focus || document.getElementById("content"))?.focus({ preventScroll: true });
    window.scrollTo(0, target?.y ?? 0);
  }, [path]);

  const go = useCallback(
    (target: string) => {
      if (target === path) {
        document.getElementById("content")?.focus();
        return;
      }
      const depth = history.state?.depth ?? 0;
      const position = { y: window.scrollY, focus: document.activeElement?.id };
      history.replaceState({ depth, position }, "");
      history.pushState({ depth: depth + 1 }, "", `#${target}`);
      setPath(target);
    },
    [path],
  );

  const back = useCallback(
    (fallback = root) => {
      if (history.state?.depth > 0) history.back();
      else {
        history.replaceState({ depth: 0 }, "", `#${fallback}`);
        setPath(fallback);
      }
    },
    [root],
  );
  return { path, go, back };
}
