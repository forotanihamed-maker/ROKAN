import { useCallback, useEffect, useState, type ReactNode } from "react";
import { AccountPanel } from "./AccountPanel";
import type { Credentials } from "./fitness";
import { arenaPhoto, fontLicense, sportImages } from "../../../packages/ui/assets";
import { digits, numberFa, weekFa } from "../../../packages/ui/format";
import { Service, SkipLink } from "../../../packages/ui/Feedback";
import { Brand, Icon } from "../../../packages/ui/Icon";
import { sportNames, type Sport } from "../../../packages/ui/lessons";
import { useCatalog } from "../../../packages/ui/useCatalog";
import { usePages } from "../../../packages/ui/usePages";
import { Dashboard, Meta, SaveButton, Blank } from "./Dashboard";
import { forLesson, guides, matches, movements, samples, type Workout } from "./practice";
import { fa as t } from "./fa";

const mainTabs = ["home", "training", "arena", "saved"] as const;
const tabIcon = { home: "home", training: "book", arena: "swords", saved: "bookmark" } as const;
const routes = [...mainTabs, "messages", "profile", "lesson"] as const;
const sports = ["boxing", "mma", "bodybuilding"] as const;
type Screen = (typeof routes)[number];
type Filter = "all" | Sport;

function PreviewArena({ selected, select }: { selected: number; select: (index: number) => void }) {
  const movement = movements[selected];
  return (
    <div className="arena-grid">
      <section className="arena-steps">
        <h2>{t.choose}</h2>
        <div className="move-options">
          {movements.map((row, i) => (
            <button type="button" key={row.title} onClick={() => select(i)} aria-pressed={selected === i}>
              <span>{digits(String(i + 1).padStart(2, "0"))}</span>
              {row.title}
            </button>
          ))}
        </div>
        <p>
          <Icon name="info" size={18} />
          {t.arenaHint}
        </p>
      </section>
      <article className="arena-art" aria-live="polite">
        <div className="versus-cover">
          <img src={arenaPhoto} alt="" />
          <span>
            <Icon name="swords" size={22} />
            {t.versus}
          </span>
        </div>
        <div>
          <h2>{movement.title}</h2>
          <dl>
            <div>
              <dt>{t.metric}</dt>
              <dd>{movement.timed ? t.seconds : t.reps}</dd>
            </div>
            <div>
              <dt>{t.camera}</dt>
              <dd>{movement.view}</dd>
            </div>
          </dl>
          <h3>{t.rule}</h3>
          <p>{movement.rule}</p>
        </div>
      </article>
    </div>
  );
}

function Detail({ workout, saved, toggle }: { workout: Workout; saved: boolean; toggle: () => void }) {
  const [step, setStep] = useState(0);
  const { guide, lesson } = workout;
  return (
    <article className="lesson-detail">
      <div className="lesson-picture">
        <img src={sportImages[workout.sport]} alt="" />
        <SaveButton label={workout.title} active={saved} toggle={toggle} />
        <div>
          <h2>{digits(workout.title)}</h2>
          {guide ? <Meta guide={guide} /> : <p>{sportNames[workout.sport]}</p>}
        </div>
      </div>
      <div className="step-copy">
        {guide ? (
          <>
            <span className="kick">
              <Icon name="layers" size={20} />
              {t.step(step + 1, guide.steps.length)}
            </span>
            <div className="step-meter" aria-hidden="true">
              {guide.steps.map(([heading], i) => (
                <i key={heading} data-lit={i <= step} />
              ))}
            </div>
            <div aria-live="polite">
              <h2>{guide.steps[step][0]}</h2>
              <p>{guide.steps[step][1]}</p>
            </div>
            <div className="step-actions">
              <button
                type="button"
                className="primary"
                onClick={() => setStep((step + 1) % guide.steps.length)}
              >
                {step === guide.steps.length - 1 ? t.restart : t.next}
                <Icon name="arrowLeft" size={18} />
              </button>
              {step > 0 && (
                <button type="button" className="text-link" onClick={() => setStep(step - 1)}>
                  {t.previous}
                </button>
              )}
            </div>
            <small>{t.note}</small>
          </>
        ) : (
          <p>{t.noGuide}</p>
        )}
        {lesson && (
          <small>
            {t.version} {numberFa(lesson.version)} · {digits(lesson.movement.title)}
          </small>
        )}
      </div>
    </article>
  );
}

function Library({
  savedOnly,
  catalog,
  favorites,
  toggle,
  go,
  query,
  setQuery,
  filter,
  setFilter,
}: {
  savedOnly: boolean;
  catalog?: ReturnType<typeof useCatalog>;
  favorites: Workout[];
  toggle: (item: Workout) => void;
  go: (target: string) => void;
  query: string;
  setQuery: (text: string) => void;
  filter: Filter;
  setFilter: (key: Filter) => void;
}) {
  const offline = catalog?.status === "error" && catalog.items.length === 0;
  const rows = savedOnly ? favorites : !catalog || offline ? samples : catalog.items.map(forLesson);
  const visible = savedOnly ? rows : rows.filter((item) => matches(item, filter, query));
  return (
    <>
      {savedOnly ? (
        <p className="muted">{t.local}</p>
      ) : (
        <div className="library-tools">
          <fieldset aria-label={t.filter} className="filter-bar">
            {(["all", ...sports] as Filter[]).map((key) => (
              <button type="button" key={key} aria-pressed={filter === key} onClick={() => setFilter(key)}>
                {key === "all" ? t.all : sportNames[key]}
              </button>
            ))}
          </fieldset>
          <label className="workout-search">
            <Icon name="search" size={18} />
            <input
              type="search"
              maxLength={100}
              placeholder={t.search}
              aria-label={t.search}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
        </div>
      )}
      {!savedOnly && catalog?.status === "loading" && (
        <div className="status-row" role="status">
          {t.loading}
        </div>
      )}
      {!savedOnly && catalog?.status === "error" && (
        <div className="status-row" role="alert">
          <Icon name="alert" size={19} />
          <span>
            {t.failed} {offline && t.disconnected}
          </span>
          <button type="button" onClick={catalog.retry} className="text-link">
            {t.retry}
          </button>
        </div>
      )}
      {!!visible.length && (
        <>
          {!savedOnly && <h2 className="list-label">{offline ? t.offlineTitle : t.sampleLibrary}</h2>}
          <div className="workout-grid">
            {visible.map((item) => {
              const id = item.lesson?.id ?? item.key;
              return (
                <article key={id}>
                  <button
                    type="button"
                    className="workout"
                    onClick={() => go(`lesson/${id}`)}
                    id={`lesson-${id}`}
                  >
                    <img src={sportImages[item.sport]} alt="" />
                    <span>
                      {sportNames[item.sport]} {item.guide && ` · ${t.time(item.guide.minutes)}`}
                    </span>
                    <strong>{digits(item.title)}</strong>
                    <span className="text-link">
                      {t.detail}
                      <Icon name="arrowLeft" size={17} />
                    </span>
                  </button>
                  <SaveButton
                    active={favorites.some((row) => row.key === item.key)}
                    label={item.title}
                    toggle={() => toggle(item)}
                  />
                </article>
              );
            })}
          </div>
        </>
      )}
      {!visible.length &&
        (savedOnly ? (
          <Blank title={t.noSaved} icon="bookmark" action={() => go("training")} label={t.browse} />
        ) : (
          catalog?.status !== "loading" &&
          (rows.length ? (
            <Blank
              title={t.noMatch}
              icon="search"
              action={() => {
                setFilter("all");
                setQuery("");
              }}
              label={t.reset}
            />
          ) : (
            <Blank title={t.empty} icon="book" action={catalog?.retry} label={t.retry} />
          ))
        ))}
    </>
  );
}

export function Athlete() {
  return import.meta.env.MODE === "pages" ? <AthleteView /> : <ConnectedAthlete />;
}

function ConnectedAthlete() {
  const catalog = useCatalog();
  const [credentials, setCredentials] = useState<Credentials | null>(null);
  const leave = useCallback(() => setCredentials(null), []);
  return <AthleteView catalog={catalog} name={credentials?.name}
    account={<AccountPanel credentials={credentials} enter={setCredentials} leave={leave} />} />;
}

function AthleteView({ catalog, name, account }: { catalog?: ReturnType<typeof useCatalog>; name?: string; account?: ReactNode }) {
  const { path, go: open, back } = usePages("home");
  const [route, id] = path.split("/");
  const page = route === "sign-in" || (route === "me" && id === "fitness")
    ? "profile" : (routes.find((value) => value === route) ?? "home");
  const [filter, setFilter] = useState<Filter>(sports.find((key) => key === id) ?? "all");
  const [query, setQuery] = useState("");
  const [selected, select] = useState(0);
  const [day, setDay] = useState(() => weekFa().today);
  const [slide, setSlide] = useState(0);
  const [favorites, setFavorites] = useState<Workout[]>([]);
  const [toast, setToast] = useState("");
  const serverLesson = catalog?.items.find((row) => row.id === id);
  const workout = serverLesson
    ? forLesson(serverLesson)
    : (samples.find((row) => row.key === id) ?? favorites.find((row) => row.lesson?.id === id));
  const headings: Record<Screen, string> = {
    home: t.home,
    training: t.training,
    arena: t.arena,
    saved: t.savedTitle,
    messages: t.messages,
    profile: t.profile,
    lesson: t.guide,
  };
  const heading = headings[page];
  useEffect(() => {
    document.title = `${heading} | ROKAN`;
  }, [heading]);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 2200);
    return () => clearTimeout(timer);
  }, [toast]);
  const isSaved = (key: string) => favorites.some((item) => item.key === key);
  function toggle(item: Workout) {
    const removed = isSaved(item.key);
    setFavorites((current) => (removed ? current.filter((row) => row.key !== item.key) : [...current, item]));
    setToast(removed ? t.removed : t.added);
  }
  function go(target: string) {
    if (target.startsWith("training")) {
      setFilter(sports.find((s) => target === `training/${s}`) ?? "all");
      setQuery("");
    }
    setToast("");
    open(target);
  }
  const active = page === "lesson" ? "training" : page;
  return (
    <div className="athlete">
      <SkipLink />
      <header className="site-top">
        <div className="wrap">
          <button className="logo-link" type="button" aria-label={t.home} onClick={() => go("home")}>
            <Brand />
          </button>
          <nav className="main-nav" aria-label={t.nav}>
            {mainTabs.map((key) => (
              <button
                key={key}
                id={`nav-${key}`}
                type="button"
                aria-current={key === active ? "page" : undefined}
                onClick={() => go(key)}
              >
                <Icon name={tabIcon[key]} size={20} />
                {t[key]}
              </button>
            ))}
          </nav>
          <div className="account-links">
            <button
              type="button"
              className="inbox"
              id="inbox"
              aria-label={t.messages}
              onClick={() => go("messages")}
            >
              <Icon name="bell" size={22} />
            </button>
            <button
              type="button"
              className="account"
              id="profile"
              onClick={() => go("profile")}
              aria-label={t.profile}
            >
              {name ? <Icon name="user" size={20} /> : <span className="portrait" aria-hidden="true" />}
              <span>{name ?? t.guest}</span>
              <Icon name="chevronDown" size={16} />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap web" tabIndex={-1} id="content">
        {page !== "home" && (
          <div className="page-title">
            <button
              type="button"
              onClick={() => back(page === "lesson" ? "training" : "home")}
              aria-label={t.back}
            >
              <Icon name="arrowRight" />
            </button>
            <h1>{heading}</h1>
            {page === "arena" && <span className="preview-tag">{t.preview}</span>}
          </div>
        )}
        {page === "home" && (
          <Dashboard
            {...{ go, day, setDay, slide, setSlide }}
            saved={isSaved(guides[slide].code)}
            toggle={() => toggle(samples[slide])}
          />
        )}
        {(page === "training" || page === "saved") && (
          <Library
            {...{ catalog, favorites, toggle, go, query, setQuery, filter, setFilter }}
            savedOnly={page === "saved"}
          />
        )}
        {page === "lesson" &&
          (workout ? (
            <Detail
              workout={workout}
              key={workout.key}
              saved={isSaved(workout.key)}
              toggle={() => toggle(workout)}
            />
          ) : catalog?.status === "loading" ? (
            <Blank title={t.loading} icon="refresh" />
          ) : (
            <Blank
              title={catalog?.status === "error" ? t.failed : t.missing}
              icon="alert"
              action={catalog?.status === "error" ? catalog.retry : () => go("training")}
              label={catalog?.status === "error" ? t.retry : t.browse}
            />
          ))}
        {page === "arena" && <PreviewArena selected={selected} select={select} />}
        {page === "messages" && (
          <Blank title={t.emptyInbox} icon="bell" action={() => go("home")} label={t.home} />
        )}
        {page === "profile" && account}
        {page === "profile" && (
          <div className="account-grid">
            <div className="profile-card">
              {!name && <span className="portrait" aria-hidden="true" />}
              <h2>{name ? t.saved : t.guest}</h2>
              <p>{t.local}</p>
              <button type="button" className="primary" onClick={() => go("saved")}>
                <Icon name="bookmark" size={18} />
                {t.saved} ({numberFa(favorites.length)})
              </button>
            </div>
            <div>
              {import.meta.env.MODE === "pages" ? (
                <section className="service-check">
                  <div className="service-row">
                    <div>
                      <h2>{t.preview}</h2>
                      <p>{t.previewHint}</p>
                    </div>
                    <button type="button" onClick={() => go("training")}>{t.browse}</button>
                  </div>
                </section>
              ) : (
                <Service area="web" />
              )}
            </div>
          </div>
        )}
      </main>
      <footer className="wrap">
        <span>{t.experiment} · ROKAN</span>
        <a href={fontLicense}>{t.license}</a>
      </footer>
      <div role="status" aria-live="polite" className="toast">
        {toast && (
          <>
            <Icon name="check" size={18} />
            {toast}
          </>
        )}
      </div>
    </div>
  );
}
