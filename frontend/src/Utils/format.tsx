// Third Party
import { formatRelativeTime } from "aa-geuthur-react";

/**
 * Formats the relative time until a date (e.g. "in 15 minutes").
 *
 * @param value The date string, timestamp or Date object
 * @param doneLabel The label to return when the ETA has already passed (default: "Done")
 * @returns Formatted ETA string or "N/A" if value is missing/invalid
 */
export function formatEta(value?: string | Date | null, doneLabel = "Done"): string {
  if (!value) {
    return "N/A";
  }

  const date = value instanceof Date ? value : new Date(value);
  if (isNaN(date.getTime())) {
    return "N/A";
  }

  if (date.getTime() <= Date.now()) {
    return doneLabel;
  }

  return formatRelativeTime(date);
}

/**
 * Renders pre-rendered HTML from the API (built server side with escaped values).
 * @param value The HTML string to render
 */
export function renderHtml(value: string) {
  return <span dangerouslySetInnerHTML={{ __html: value }} />;
}
