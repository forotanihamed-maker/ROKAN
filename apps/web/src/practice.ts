import content from "../../mobile/assets/practice.fa.json";
import type { Lesson, Sport } from "../../../packages/ui/lessons";
import { sportNames } from "../../../packages/ui/lessons";
import { normalize } from "../../../packages/ui/format";

export const movements = content.arena;
export const guides = content.guides.map((item) => {
  if (!Object.hasOwn(sportNames, item.sport)) throw new Error("Unknown practice sport");
  return { ...item, sport: item.sport as Sport };
});
export type Guide = (typeof guides)[number];
export type Workout = { key: string; sport: Sport; title: string; guide?: Guide; lesson?: Lesson };
export const samples: Workout[] = guides.map((guide) => ({
  key: guide.code,
  sport: guide.sport,
  title: guide.title,
  guide,
}));

export function forLesson(lesson: Lesson): Workout {
  const guide = guides.find((row) => row.code === lesson.movement.code && row.sport === lesson.sport);
  return { key: guide?.code ?? lesson.id, sport: lesson.sport, title: lesson.title, guide, lesson };
}

export function matches(item: Workout, sport: Sport | "all", query: string) {
  return (
    (sport === "all" || item.sport === sport) &&
    normalize(
      [item.title, item.guide?.short, sportNames[item.sport], item.lesson?.movement.title].join(" "),
    ).includes(normalize(query))
  );
}

// Demonstration week, separate from athlete records and from the duel arena.
export function schedule(day: number) {
  return day === 6 ? [] : [guides[day % 3], guides[(day + 1) % 3]];
}
