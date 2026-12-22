import { Icon } from "./Icon";
import { useHealth } from "./useCatalog";
import { SampleLessons } from "./SampleLessons";
import "./service.css";

const labels = {
  skip: "رفتن به محتوای اصلی",
  status: "وضعیت سرویس",
  retry: "بررسی دوباره",
  checking: "در حال بررسی اتصال",
  ready: "اتصال برقرار است",
  offline: "اتصال برقرار نشد",
};

export function SkipLink() {
  return (
    <button
      type="button"
      className="skip-link"
      onClick={() => {
        document.getElementById("content")?.focus();
      }}
    >
      {labels.skip}
    </button>
  );
}

export function Service({ area }: { area: "admin" | "web" }) {
  const { state, check } = useHealth();
  return (
    <section className="service-check" data-state={state}>
      <div className="service-row">
        <div>
          <h2>{labels.status}</h2>
          <p role="status">
            <Icon name={state === "ready" ? "check" : state === "offline" ? "alert" : "refresh"} size={17} />
            {labels[state]}
          </p>
        </div>
        <button type="button" disabled={state === "checking"} onClick={check}>
          <Icon name="refresh" size={16} />
          {labels.retry}
        </button>
      </div>
      {state === "ready" && <SampleLessons area={area} />}
    </section>
  );
}
