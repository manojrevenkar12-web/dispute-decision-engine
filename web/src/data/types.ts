export type Metrics = Record<string, number | null>;
export type Claim = { id: string; text: string; held: boolean; value: number; min?: number; max?: number };
export type Series = {
  weeks: number[];
  net_per_1k: number[];
  oracle_net_per_1k: number[];
  calibration?: [number, number][];
  by_category: Record<string, { fight_rate: number; oracle_fight_rate: number }>;
};
export type Report = {
  source: "dev" | "heldout";
  seeds: number[];
  labels: Record<string, string>;
  summary: Record<string, Metrics>;
  claims: Claim[];
  series: Record<string, Series>;
  tiles: Record<string, number | null>;
  drift: { week: number; category: string; logit_shift: number; _story?: string };
  history_weeks: number;
};
export const MAIN = ["fight_all", "reason_code_rules", "first_model", "platform"];
export const COLOR: Record<string, string> = {
  fight_all: "var(--all)",
  reason_code_rules: "var(--rules)",
  first_model: "var(--first)",
  platform: "var(--platform)",
};
