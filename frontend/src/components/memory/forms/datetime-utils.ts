"use client";

function pad2(value: number): string {
  return value.toString().padStart(2, "0");
}

/**
 * Convert an ISO-like value to datetime-local format (YYYY-MM-DDTHH:mm).
 */
export function toDatetimeLocal(value: string | null | undefined): string {
  if (!value) return "";
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return value;

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";

  const datePart = `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
  const timePart = `${pad2(date.getHours())}:${pad2(date.getMinutes())}`;
  return `${datePart}T${timePart}`;
}
