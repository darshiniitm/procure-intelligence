export const money = (n: number | null | undefined) =>
  n == null ? "" : n.toLocaleString("en-US", { style: "currency", currency: "USD" });
export const pct = (n: number | null | undefined) => (n == null ? "" : `${(n * 100).toFixed(1)}%`);

// Filters travel in the URL so every drill-down link keeps them.
export const FILTER_KEYS = ["date_from", "date_to", "business_unit", "category"] as const;
export function qs(params: Record<string, string | null | undefined>) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v) u.set(k, v);
  return u.toString();
}
