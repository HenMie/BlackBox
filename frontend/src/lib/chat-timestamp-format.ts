export type ChatTimestampFormat = "time_only" | "time_with_date" | "relative";

const MS_PER_MINUTE = 60_000;
const MS_PER_HOUR = 60 * MS_PER_MINUTE;
const MS_PER_DAY = 24 * MS_PER_HOUR;

interface FormatRelativeTimeOptions {
  date: Date;
  now: Date;
  locale: string;
}

interface FormatChatTimestampOptions {
  createdAt: string;
  now?: Date;
  locale: string;
  format: ChatTimestampFormat;
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

export function formatRelativeTime({ date, now, locale }: FormatRelativeTimeOptions): string {
  const diff = now.getTime() - date.getTime();
  const minutes = Math.floor(diff / MS_PER_MINUTE);
  const hours = Math.floor(diff / MS_PER_HOUR);
  const days = Math.floor(diff / MS_PER_DAY);
  const formatter = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });

  if (minutes < 1) return formatter.format(0, "minute");
  if (minutes < 60) return formatter.format(-minutes, "minute");
  if (hours < 24) return formatter.format(-hours, "hour");
  if (days < 7) return formatter.format(-days, "day");
  return date.toLocaleDateString(locale, { month: "short", day: "numeric" });
}

export function formatChatTimestamp({
  createdAt,
  now = new Date(),
  locale,
  format,
}: FormatChatTimestampOptions): string {
  const targetDate = new Date(createdAt);
  if (Number.isNaN(targetDate.getTime())) {
    throw new Error(`Invalid chat timestamp: ${createdAt}`);
  }
  const hours = pad(targetDate.getHours());
  const minutes = pad(targetDate.getMinutes());

  if (format === "time_only") {
    return `${hours}:${minutes}`;
  }

  if (format === "time_with_date") {
    return `${hours}:${minutes} ${pad(targetDate.getFullYear() % 100)}-${pad(
      targetDate.getMonth() + 1,
    )}-${pad(targetDate.getDate())}`;
  }

  return formatRelativeTime({ date: targetDate, now, locale });
}
