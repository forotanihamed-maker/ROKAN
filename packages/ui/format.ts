const fa = "fa-IR-u-ca-persian-nu-arabext";
const tehran = { timeZone: "Asia/Tehran" };
const full = new Intl.DateTimeFormat(fa, {
  ...tehran,
  weekday: "long",
  year: "numeric",
  month: "long",
  day: "numeric",
});
const day = new Intl.DateTimeFormat(fa, { ...tehran, day: "numeric" });
const weekday = new Intl.DateTimeFormat("en-US", { ...tehran, weekday: "short" });
const numbers = new Intl.NumberFormat(fa, { maximumFractionDigits: 2 });
const numerals = "۰۱۲۳۴۵۶۷۸۹";

export function digits(value: string) {
  return value.replace(/[0-9٠-٩]/g, (ch) => numerals[ch.charCodeAt(0) % 16]);
}

export function numberFa(value: number) {
  if (!Number.isFinite(value)) throw new RangeError("Invalid number");
  return numbers.format(value);
}

export function toman(rials: number) {
  if (!Number.isSafeInteger(rials)) throw new RangeError("Expected integer rials");
  const amount = Math.abs(rials);
  const fraction = amount % 10;
  return (
    (rials < 0 ? "−" : "") +
    numberFa(Math.floor(amount / 10)) +
    (fraction ? `٫${numerals[fraction]}` : "") +
    " تومان"
  );
}

export function dateFa(date = new Date()) {
  const parts = Object.fromEntries(full.formatToParts(date).map((part) => [part.type, part.value]));
  return `${parts.weekday}، ${parts.day} ${parts.month} ${parts.year}`;
}

export function weekFa(date = new Date()) {
  const today = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"].indexOf(weekday.format(date));
  const days = Array.from({ length: 7 }, (_, index) => {
    const at = new Date(date.getTime() + (index - today) * 86400000);
    return { day: day.format(at), label: dateFa(at) };
  });
  return { today, days };
}

export const normalize = (text: string) =>
  digits(text)
    .normalize("NFC")
    .replace(/ي/g, "ی")
    .replace(/ك/g, "ک")
    .replace(/[\s\u200c\u064b-\u065f]/g, "")
    .toLowerCase();
