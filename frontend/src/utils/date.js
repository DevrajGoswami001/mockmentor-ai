const DEFAULT_DATE_OPTIONS = {
  year: "numeric",
  month: "short",
  day: "numeric",
};

export function formatDate(value, options = DEFAULT_DATE_OPTIONS) {
  if (!value) return "—";
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, options).format(date);
}
