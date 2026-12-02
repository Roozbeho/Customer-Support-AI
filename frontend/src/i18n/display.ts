export const businessZone = "Asia/Tehran";

const numbers = new Intl.NumberFormat("fa-IR");
const dates = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  timeZone: businessZone,
  dateStyle: "medium",
  timeStyle: "short",
});
const days = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  timeZone: businessZone,
  dateStyle: "medium",
});
const iso = new Intl.DateTimeFormat("sv-SE", {
  timeZone: businessZone,
  dateStyle: "short",
});

export const digits = (value: number) => numbers.format(value);
export const formatInstant = (value: string) => dates.format(new Date(value));
export const formatDay = (value: string) =>
  days.format(new Date(`${value}T12:00:00Z`));

export function defaultDateRange(now: Date = new Date()) {
  const today = iso.format(now);
  return { date_from: nextDay(today, -29), date_to: today };
}

export function nextDay(date: string, delta = 1) {
  const utc = new Date(`${date}T00:00:00Z`);
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(date) ||
    !Number.isFinite(utc.valueOf()) ||
    utc.toISOString().slice(0, 10) !== date
  ) {
    throw new Error("Invalid ISO date");
  }
  utc.setUTCDate(utc.getUTCDate() + delta);
  return utc.toISOString().slice(0, 10);
}

const zonedTime = new Intl.DateTimeFormat("sv-SE", {
  timeZone: businessZone,
  dateStyle: "short",
  timeStyle: "medium",
});

function localMilliseconds(t: number) {
  return Date.parse(zonedTime.format(t).replace(" ", "T") + "Z");
}

export function tehranInstant(date: string, time = "00:00") {
  nextDay(date, 0);
  if (!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(time))
    throw new Error("Invalid Tehran time");
  const wall = Date.parse(`${date}T${time}:00Z`);
  const previousDay = wall - 86_400_000;
  const offset = localMilliseconds(previousDay) - previousDay;
  const instant = wall - offset;
  const adjusted = instant + wall - localMilliseconds(instant);
  // At skipped historical midnight retain the pre-transition offset.
  return new Date(
    localMilliseconds(adjusted) === wall ? adjusted : instant,
  ).toISOString();
}

const statuses: Record<string, string> = {
  PENDING: "در انتظار",
  RUNNING: "در حال اجرا",
  SUCCEEDED: "انجام شده",
  RETRY_PENDING: "در صف تلاش دوباره",
  SKIPPED: "رد شده از فرایند",
  QUEUED: "در صف",
  PROCESSING: "در حال پردازش",
  NEEDS_REVIEW: "نیازمند بازبینی",
  COMPLETED: "انجام شده",
  FAILED: "ناموفق",
  CANCELLED: "لغو شده",
  OPEN: "باز",
  ASSIGNED: "واگذار شده",
  IN_PROGRESS: "در حال رسیدگی",
  WAITING_FOR_CUSTOMER: "در انتظار مشتری",
  RESOLVED: "حل شده",
  CLOSED: "بسته",
  REJECTED: "رد شده",
  APPROVED: "تأیید شده",
  CORRECTED: "اصلاح شده",
};

export const statusLabel = (label: string) =>
  statuses[label.toUpperCase()] ?? "وضعیت نامشخص";
