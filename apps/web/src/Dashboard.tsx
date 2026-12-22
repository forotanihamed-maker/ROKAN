import { Icon, type IconName } from "../../../packages/ui/Icon";
import { hero, arenaPhoto, sportImages } from "../../../packages/ui/assets";
import { sportNames } from "../../../packages/ui/lessons";
import { weekFa, dateFa } from "../../../packages/ui/format";
import { fa as t } from "./fa";
import { guides, schedule, type Guide } from "./practice";

type Open = (path: string) => void;
const tiles = [
  { key: "boxing", label: sportNames.boxing, photo: sportImages.boxing },
  { key: "mma", label: sportNames.mma, photo: sportImages.mma },
  { key: "bodybuilding", label: sportNames.bodybuilding, photo: sportImages.bodybuilding },
  { key: "arena", label: t.arena, photo: arenaPhoto },
] as const;

export function SaveButton({ active, toggle, label }: { active: boolean; toggle: () => void; label: string }) {
  const action = active ? t.unsave : t.save;
  return (
    <button
      type="button"
      className="bookmark"
      aria-pressed={active}
      aria-label={`${action}، ${label}`}
      title={action}
      onClick={toggle}
    >
      <Icon name="bookmark" filled={active} size={21} />
    </button>
  );
}

export function Meta({ guide }: { guide: Guide }) {
  return (
    <div className="workout-meta">
      <span>
        <Icon name="clock" size={17} />
        {t.time(guide.minutes)}
      </span>
      <span>
        <Icon name="levels" size={17} />
        {t.levels}
      </span>
      <span>{sportNames[guide.sport]}</span>
    </div>
  );
}

function Week({ day, setDay, go }: { day: number; setDay: (value: number) => void; go: Open }) {
  const week = weekFa();
  const plan = schedule(day);
  return (
    <section className="weekly" aria-labelledby="weekly-title">
      <div className="row-head">
        <h2 id="weekly-title">{t.week}</h2>
        <span className="preview-tag">{t.sample}</span>
      </div>
      <fieldset className="week-days" aria-label={t.dayChoice}>
        {week.days.map((date, i) => (
          <button
            key={date.label}
            type="button"
            aria-label={date.label}
            aria-current={week.today === i ? "date" : undefined}
            aria-pressed={i === day}
            onClick={() => setDay(i)}
          >
            <span>{t.days[i]}</span>
            <strong>{date.day}</strong>
          </button>
        ))}
      </fieldset>
      <div className="plan" aria-live="polite">
        {plan.length === 0 ? (
          <div className="rest">
            <strong>{t.rest}</strong>
            <p>{t.restNote}</p>
          </div>
        ) : (
          plan.map((row) => (
            <button
              key={row.code}
              id={`plan-${row.code}`}
              className="plan-item"
              type="button"
              onClick={() => go(`lesson/${row.code}`)}
            >
              <span className={`plan-symbol ${row.sport}`}>
                <Icon
                  name={row.sport === "boxing" ? "boxing" : row.sport === "mma" ? "shield" : "dumbbell"}
                  size={22}
                />
              </span>
              <span>
                <strong>{row.short}</strong>
                <small>
                  {sportNames[row.sport]} · {t.time(row.minutes)}
                </small>
              </span>
              <Icon name="chevronLeft" size={17} />
            </button>
          ))
        )}
      </div>
    </section>
  );
}

export function Dashboard({
  day,
  setDay,
  slide,
  setSlide,
  saved,
  toggle,
  go,
}: {
  day: number;
  setDay: (n: number) => void;
  slide: number;
  setSlide: (n: number) => void;
  saved: boolean;
  toggle: () => void;
  go: Open;
}) {
  const current = guides[slide];
  return (
    <>
      <div className="welcome">
        <h1>
          {t.hello}
          <span className="stripes" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
        </h1>
        <span>
          <Icon name="calendar" size={18} />
          {dateFa()}
        </span>
      </div>
      <div className="overview">
        <section className={`featured ${current.sport}`} aria-label={t.featured}>
          <img
            alt=""
            src={current.sport === "boxing" ? hero : sportImages[current.sport]}
            fetchPriority="high"
          />
          <div className="hero-copy">
            <span className="kick">
              <Icon name="bolt" size={18} filled />
              {t.featured}
            </span>
            <div aria-live="polite">
              <h2>{current.short}</h2>
              <Meta guide={current} />
            </div>
            <div className="hero-actions">
              <button
                type="button"
                className="primary"
                id="featured-workout"
                onClick={() => go(`lesson/${current.code}`)}
              >
                {t.detail}
                <Icon name="arrowLeft" size={20} />
              </button>
              <SaveButton active={saved} toggle={toggle} label={current.short} />
            </div>
          </div>
          <fieldset className="pager" aria-label={t.selectable}>
            {guides.map((row, i) => (
              <button
                type="button"
                key={row.code}
                aria-label={row.short}
                aria-pressed={i === slide}
                onClick={() => setSlide(i)}
              >
                <span />
              </button>
            ))}
          </fieldset>
        </section>
        <Week day={day} setDay={setDay} go={go} />
        <section className="choices" aria-labelledby="choose-sport">
          <div className="row-head">
            <h2 id="choose-sport">{t.sports}</h2>
            <button type="button" className="text-link" id="explore" onClick={() => go("training")}>
              {t.seeAll}
              <Icon name="arrowLeft" size={18} />
            </button>
          </div>
          <div className="disciplines">
            {tiles.map(({ key, label, photo }) => (
              <button
                type="button"
                key={key}
                id={`sport-${key}`}
                className={`discipline ${key}`}
                onClick={() => go(key === "arena" ? "arena" : `training/${key}`)}
              >
                <img alt="" src={photo} />
                <span className="tile-title">
                  {key === "arena" && <Icon name="swords" size={23} />}
                  {label}
                </span>
                <span className="tile-arrow">
                  <Icon name="arrowLeft" size={19} />
                </span>
              </button>
            ))}
          </div>
        </section>
      </div>
    </>
  );
}

export function Blank({
  title,
  icon,
  description,
  action,
  label,
}: {
  title: string;
  icon: IconName;
  description?: string;
  action?: () => void;
  label?: string;
}) {
  return (
    <div className="blank" role="status">
      <Icon name={icon} size={32} />
      <h2>{title}</h2>
      {description && <p>{description}</p>}
      {action && (
        <button type="button" onClick={action} className="primary">
          {label}
        </button>
      )}
    </div>
  );
}
