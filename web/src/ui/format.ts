export const fmt = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined ? "–" : v.toLocaleString("en-GB", { maximumFractionDigits: digits, minimumFractionDigits: digits });
export const pct = (v: number | null | undefined, digits = 1) => (v === null || v === undefined ? "–" : `${(100 * v).toFixed(digits)}%`);
export const eur = (v: number | null | undefined) => (v === null || v === undefined ? "–" : `€${Math.round(v).toLocaleString("en-GB")}`);
