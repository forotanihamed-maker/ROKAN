import { useEffect, useState } from "react";
import { Brand, Icon, type IconName } from "../../../packages/ui/Icon";
import { Service, SkipLink } from "../../../packages/ui/Feedback";
import { fontLicense, sportImages } from "../../../packages/ui/assets";
import { dateFa, digits, normalize, numberFa } from "../../../packages/ui/format";
import { sportNames, type Lesson, type Sport } from "../../../packages/ui/lessons";
import { StaffPanel } from "./StaffPanel";
import type { Catalog } from "../../../packages/ui/catalog";
import { usePages } from "../../../packages/ui/usePages";
import { copy as t } from "./copy";

const sports: Sport[] = ["boxing", "mma", "bodybuilding"];
const pages = { overview: "grid", library: "book", service: "activity" } as const;
type Page = keyof typeof pages;
type Filter = Sport | "all";

declare const __ROKAN_DEMO_LESSONS__: Lesson[];

function LessonDetail({ lesson }: { lesson: Lesson }) {
  return (
    <article className="admin-detail">
      <img src={sportImages[lesson.sport]} alt="" />
      <div>
        <span className="admin-badge">
          <Icon name="eye" size={17} />
          {t.readonly}
        </span>
        <h2>{digits(lesson.title)}</h2>
        <dl>
          <div>
            <dt>{t.sport}</dt>
            <dd>{sportNames[lesson.sport]}</dd>
          </div>
          <div>
            <dt>{t.movement}</dt>
            <dd>{digits(lesson.movement.title)}</dd>
          </div>
          <div>
            <dt>{t.version}</dt>
            <dd>{numberFa(lesson.version)}</dd>
          </div>
          <div>
            <dt>{t.revision}</dt>
            <dd dir="ltr">{lesson.id}</dd>
          </div>
        </dl>
      </div>
    </article>
  );
}

function LessonList({ items, view }: { items: Lesson[]; view: (id: string) => void }) {
  return (
    <table className="admin-table">
      <thead>
        <tr>
          {[t.name, t.sport, t.movement, t.version, t.view].map((label) => (
            <th scope="col" key={label}>
              {label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.id}>
            <th scope="row">
              <button type="button" id={`row-${item.id}`} onClick={() => view(item.id)}>
                <img src={sportImages[item.sport]} alt="" />
                <span>{digits(item.title)}</span>
              </button>
            </th>
            <td>
              <span className={`admin-tag ${item.sport}`}>{sportNames[item.sport]}</span>
            </td>
            <td>{digits(item.movement.title)}</td>
            <td>
              <span className="admin-v">{t.version} </span>
              {numberFa(item.version)}
            </td>
            <td>
              <Icon name="chevronLeft" size={19} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Notice({
  icon,
  message,
  action,
  label,
}: {
  icon: IconName;
  message: string;
  action?: () => void;
  label?: string;
}) {
  return (
    <div className="admin-notice" role={icon === "alert" ? "alert" : "status"}>
      <Icon name={icon} />
      {message}
      {action && (
        <button type="button" className="admin-btn" onClick={action}>
          {label}
        </button>
      )}
    </div>
  );
}

export function Admin() {
  return import.meta.env.MODE === "pages" ? (
    <AdminView items={__ROKAN_DEMO_LESSONS__} status="ready" />
  ) : (
    <StaffPanel List={LessonList} Detail={LessonDetail} />
  );
}

function AdminView({ items, status, retry }: Pick<Catalog, "items" | "status"> & { retry?: () => void }) {
  const { path, go, back } = usePages("overview");
  const [route, id] = path.split("/");
  const detail = route === "lesson" && !!id;
  const page: Page = detail || route === "library" ? "library" : route === "service" ? "service" : "overview";
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const selected = items.find((item) => item.id === id);
  const visible =
    page === "overview"
      ? items.slice(0, 5)
      : items.filter(
          (item) =>
            (filter === "all" || filter === item.sport) &&
            normalize([item.title, item.movement.title, sportNames[item.sport]].join(" ")).includes(
              normalize(query),
            ),
        );
  const heading = detail ? t.detail : t.pages[page];
  const library = (sport: Filter) => {
    setFilter(sport);
    setQuery("");
    go("library");
  };
  useEffect(() => {
    document.title = `${heading} | ${t.panel} ROKAN`;
  }, [heading]);

  return (
    <div className="admin-app">
      <SkipLink />
      <aside>
        <div className="admin-brand">
          <Brand />
          <span>{t.panel}</span>
        </div>
        <nav aria-label={t.navigation}>
          {(Object.keys(pages) as Page[]).map((key) => (
            <button
              key={key}
              type="button"
              aria-current={key === page ? "page" : undefined}
              onClick={() => go(key)}
              id={`admin-${key}`}
            >
              <Icon name={pages[key]} size={20} />
              {t.pages[key]}
            </button>
          ))}
        </nav>
        <div className="admin-foot">
          <p>
            <Icon name="shield" size={17} />
            {t.readonly}
          </p>
          <a href={fontLicense}>{t.licence}</a>
        </div>
      </aside>
      <main id="content" tabIndex={-1} className="admin">
        <header className="admin-top">
          <div>
            {page !== "overview" && (
              <button
                type="button"
                className="admin-back"
                aria-label={t.back}
                onClick={() => back(detail ? "library" : "overview")}
              >
                <Icon name="arrowRight" />
              </button>
            )}
            <h1>{heading}</h1>
            <span className="admin-badge">{t.sample}</span>
          </div>
          <span className="admin-date">
            <Icon name="calendar" size={17} />
            {dateFa()}
          </span>
        </header>
        {page === "service" ? (
          import.meta.env.MODE === "pages" ? (
            <section className="service-check">
              <div className="service-row">
                <div>
                  <h2>{t.preview}</h2>
                  <p>{t.previewInfo}</p>
                </div>
                <button type="button" onClick={() => library("all")}>{t.seeAll}</button>
              </div>
            </section>
          ) : (
            <Service area="admin" />
          )
        ) : (
          <>
            {page === "overview" && (
              <>
                <div className="admin-insight">
                  <h2>{t.summary}</h2>
                  {retry ? (
                    <button type="button" onClick={retry} disabled={status === "loading"} className="admin-btn">
                      <Icon name="refresh" size={16} />
                      {t.refresh}
                    </button>
                  ) : (
                    <a href="../" className="admin-link">
                      {t.athlete}
                      <Icon name="arrowLeft" size={16} />
                    </a>
                  )}
                </div>
                <div className="admin-sports">
                  {sports.map((sport) => (
                    <button type="button" key={sport} id={`card-${sport}`} onClick={() => library(sport)}>
                      <img src={sportImages[sport]} alt="" />
                      <strong>{sportNames[sport]}</strong>
                      <span>
                        {status === "ready"
                          ? t.count(numberFa(items.filter((row) => row.sport === sport).length))
                          : "—"}
                        <Icon name="arrowLeft" size={17} />
                      </span>
                    </button>
                  ))}
                </div>
              </>
            )}
            {detail ? (
              <>
                {selected ? (
                  <LessonDetail lesson={selected} />
                ) : status === "ready" ? (
                  <Notice message={t.unavailable} icon="info" action={() => library("all")} label={t.seeAll} />
                ) : null}
                {status === "loading" && <Notice message={t.loading} icon="refresh" />}
                {status === "error" && <Notice icon="alert" message={t.error} label={t.retry} action={retry} />}
              </>
            ) : (
              <section className="admin-library" aria-labelledby="library-title">
                <div className="admin-head">
                  <h2 id="library-title">
                    {t.list}
                    {status === "ready" && <span>{numberFa(visible.length)}</span>}
                  </h2>
                  {page === "overview" ? (
                    <button className="admin-link" id="see-all" type="button" onClick={() => library("all")}>
                      {t.seeAll}
                      <Icon name="arrowLeft" size={18} />
                    </button>
                  ) : (
                    <label className="admin-search">
                      <Icon name="search" size={19} />
                      <input
                        type="search"
                        value={query}
                        aria-label={t.search}
                        placeholder={t.search}
                        onChange={(event) => setQuery(event.target.value)}
                        maxLength={90}
                      />
                    </label>
                  )}
                </div>
                {page === "library" && (
                  <fieldset className="admin-filter" aria-label={t.filter}>
                    {(["all", ...sports] as Filter[]).map((s) => (
                      <button type="button" key={s} aria-pressed={filter === s} onClick={() => setFilter(s)}>
                        {s === "all" ? t.all : sportNames[s]}
                      </button>
                    ))}
                  </fieldset>
                )}
                {status === "loading" && <Notice icon="refresh" message={t.loading} />}
                {status === "error" && <Notice icon="alert" message={t.error} action={retry} label={t.retry} />}
                {status === "ready" &&
                  !visible.length &&
                  (items.length ? (
                    <Notice icon="search" message={t.noMatch} label={t.reset} action={() => library("all")} />
                  ) : (
                    <Notice icon="book" message={t.empty} label={t.refresh} action={retry} />
                  ))}
                {!!visible.length && <LessonList items={visible} view={(key) => go(`lesson/${key}`)} />}
                <p className="admin-caption">
                  <Icon name="info" size={16} />
                  {t.scope}
                </p>
              </section>
            )}
          </>
        )}
        <a href={fontLicense} className="admin-licence">
          {t.licence}
        </a>
      </main>
    </div>
  );
}
