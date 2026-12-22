const paths = {
  home: "M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
  grid: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6Zm0 0v14",
  activity: "M2 12h5l3-9 4 18 3-9h5",
  x: "M6 6l12 12M6 18 18 6",
  search: "M18 10.5a7.5 7.5 0 1 0-15 0 7.5 7.5 0 0 0 15 0ZM16 16l5 5",
  refresh: "M21 10a9 9 0 0 0-15-5L3 8m0-5v5h5M3 14a9 9 0 0 0 15 5l3-3m0 5v-5h-5",
  check: "M4 12l5 5L20 6",
  alert: "M12 8v5m0 3v.1M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z",
  info: "M12 11v5m0-8v.1M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z",
  chevronLeft: "m15 6-6 6 6 6",
  chevronRight: "m9 6 6 6-6 6",
  chevronDown: "m6 9 6 6 6-6",
  arrowLeft: "M20 12H4m7 7-7-7 7-7",
  arrowRight: "M4 12h16m-7 7 7-7-7-7",
  bell: "M18.5 9a6.5 6.5 0 1 0-13 0c0 5-2.5 5-2.5 8h18c0-3-2.5-3-2.5-8ZM10 20a2.4 2.4 0 0 0 4 0",
  user: "M16.3 7.5a4.3 4.3 0 1 1-8.6 0 4.3 4.3 0 1 1 8.6 0ZM4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1",
  dumbbell:
    "M3 9l-1 1 5 5 2-2m-5-6 2-2 7 7-2 2Zm10 12 2 2 2-2-7-7-2 2Zm-4-5 8-8 2 2-8 8M14 4l2-2 6 6-2 2Zm-1 3 6 6",
  boxing:
    "M6 16c-3-2-3-8-2-10 1-3 4-4 8-4 4 0 7 2 7 5v3c0 3-1 5-3 6v5H6Zm0 0h10M5 12c2-4 5-4 7 0M16 16l4-4c2-3-1-5-3-4l-3 3",
  swords:
    "M3 3l4 .5L18 15l-3 3L3.5 7ZM14 19l5-5m-2 3 4 4M14.5 7.5l3-4L21 3l-.5 4-3.4 3.5M9.5 14.5 7 17l-1-1 2-2m-3 0 5 5m-3-2-4 4",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 6v6l4 2",
  calendar: "M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM7 3v4M17 3v4M3 10h18M8 15h1m4 0h1",
  shield: "M12 2c3 2 6 3 9 3 0 10-3 14-9 17-6-3-9-7-9-17 3 0 6-1 9-3ZM8 12l3 3 5-6",
  layers: "m12 3 10 5-10 5L2 8ZM2 12l10 5 10-5M2 16l10 5 10-5",
  eye: "M2 12q10-16 20 0-10 16-20 0ZM15 12a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z",
  bookmark: "M6 3h12q1 0 1 1v17l-7-4-7 4V4q0-1 1-1Z",
  server: "M3 4h18v6H3zM3 14h18v6H3zM7 7h.1M7 17h.1",
  bolt: "M14 2 4 14h7l-1 8 10-12h-7Z",
  levels: "M5 20v-4m7 4V10m7 10V4",
  play: "M6 4q0-2 2-1l13 8q1 1 0 2L8 21q-2 1-2-1Z",
  trophy: "M6 3h12v6a6 6 0 1 1-12 0ZM6 5H2v2a5 5 0 0 0 5 5m11-7h4v2a5 5 0 0 1-5 5m-5 3v5m-5 1h10",
  target: "M21 12a9 9 0 1 1-9-9m5 9a5 5 0 1 1-5-5m0 5 6-6m-1 1V4l3-3v3h3l-3 3Z",
};
export type IconName = keyof typeof paths;
export function Icon({ name, size = 21, filled = false }: { name: IconName; size?: number; filled?: boolean }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill={filled ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  );
}

export function Brand() {
  return (
    <span className="rokan-mark" dir="ltr">
      <svg width="36" height="33" viewBox="0 0 35 32" aria-hidden="true">
        <path fill="currentColor" d="M10 1h16c11 0 10 14 0 18l6 12H21l-6-15 8-3 1-4H7zM6 13h9L9 31H0z" />
      </svg>
      ROKAN
    </span>
  );
}
