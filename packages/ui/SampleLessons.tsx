import { useEffect, useRef, useState } from "react";
import { digits, numberFa } from "./format.ts";
import { type LessonPage, loadLessons, sportNames } from "./lessons.ts";

const labels = {
  busy: "در حال دریافت…",
  retry: "تلاش دوباره",
  view: "مشاهدهٔ درس‌های نمونه",
  next: "صفحهٔ بعد",
  first: "بازگشت به صفحهٔ اول",
  title: "درس‌های نمونه",
  empty: "درسی برای نمایش وجود ندارد.",
  error: "دریافت درس‌ها ممکن نشد.",
  version: (value: number) => ` · نسخهٔ ${numberFa(value)}`,
};

export function SampleLessons({ area }: { area: "web" | "admin" }) {
  const [page, setPage] = useState<LessonPage | null>(null);
  const [status, setStatus] = useState<"idle" | "busy" | "error">("idle");
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);

  async function read() {
    const controller = new AbortController();
    pending.current = controller;
    setStatus("busy");
    const result = await loadLessons(page?.next ?? null, controller.signal);
    if (controller.signal.aborted) return;
    if (result) setPage(result);
    setStatus(result ? "idle" : "error");
  }

  const label =
    status === "busy"
      ? labels.busy
      : status === "error"
        ? labels.retry
        : !page
          ? labels.view
          : page.next
            ? labels.next
            : labels.first;

  return (
    <div className="samples">
      <div aria-live="polite">
        {page && (
          <>
            <h2>{labels.title}</h2>
            {page.items.length === 0 ? (
              <p>{labels.empty}</p>
            ) : (
              <ul>
                {page.items.map((lesson) => (
                  <li key={lesson.id}>
                    <span>{digits(lesson.title)}</span>
                    <small>
                      {sportNames[lesson.sport]}
                      {area === "admin" && labels.version(lesson.version)}
                    </small>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        {status === "error" && <p>{labels.error}</p>}
      </div>
      <button type="button" disabled={status === "busy"} onClick={read}>
        {label}
      </button>
    </div>
  );
}
