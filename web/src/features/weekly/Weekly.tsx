import { useState } from "react";
import { COLOR, type Report } from "../../data/types";
import { Segmented } from "../../ui/Segmented";
import "./weekly.css";

const W = 720;
const H = 230;
const PAD = { l: 52, r: 12, t: 12, b: 28 };
const LINES = ["reason_code_rules", "first_model", "platform"];

function smooth(v: number[], k = 4) {
  return v.map((_, i) => {
    const s = v.slice(Math.max(0, i - k + 1), i + 1);
    return s.reduce((a, b) => a + b, 0) / s.length;
  });
}

/** Net recovered per 1,000 disputes, week by week, with the issuer change marked. */
export function Weekly({ report }: { report: Report }) {
  const [mode, setMode] = useState<"avg" | "raw">("avg");
  const lines = LINES.filter((k) => report.series[k]);
  if (!lines.length) return <p className="muted">No weekly series in this results file.</p>;
  const weeks = report.series[lines[0]].weeks;
  const get = (v: number[]) => (mode === "avg" ? smooth(v) : v);
  const oracle = get(report.series[lines[0]].oracle_net_per_1k);
  const all = [...oracle, ...lines.flatMap((k) => get(report.series[k].net_per_1k))];
  const lo = Math.min(0, ...all);
  const hi = Math.max(...all);
  const x = (i: number) => PAD.l + (i / (weeks.length - 1)) * (W - PAD.l - PAD.r);
  const y = (v: number) => PAD.t + (1 - (v - lo) / (hi - lo)) * (H - PAD.t - PAD.b);
  const path = (v: number[]) => v.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p).toFixed(1)}`).join("");
  const driftIdx = weeks.indexOf(report.drift.week);
  const ticks = [0, Math.round(hi / 2 / 1000) * 1000, Math.floor(hi / 1000) * 1000];
  return (
    <section className="weekly" aria-labelledby="weekly-title">
      <div className="weekly__head">
        <div>
          <h2 id="weekly-title">Week by week</h2>
          <p className="muted small">Net recovered per 1,000 disputes. Dashed: perfect knowledge. Grey band: issuers stop accepting tracking alone as proof of delivery.</p>
        </div>
        <Segmented label="Smoothing" options={[{ value: "avg", label: "4-week average" }, { value: "raw", label: "Each week" }]} value={mode} onChange={setMode} />
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="weekly__svg" role="img" aria-label="Net recovered per 1,000 disputes by week for each design">
        {driftIdx >= 0 && <rect x={x(driftIdx)} y={PAD.t} width={W - PAD.r - x(driftIdx)} height={H - PAD.t - PAD.b} className="weekly__drift" />}
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} className="weekly__grid" />
            <text x={PAD.l - 6} y={y(t) + 4} textAnchor="end" className="weekly__tick">
              €{(t / 1000).toFixed(0)}k
            </text>
          </g>
        ))}
        {[0, Math.floor(weeks.length / 2), weeks.length - 1].map((i, k) => (
          <text key={i} x={x(i)} y={H - 8} textAnchor={k === 0 ? "start" : k === 2 ? "end" : "middle"} className="weekly__tick">
            week {weeks[i]}
          </text>
        ))}
        <path d={path(oracle)} className="weekly__oracle" />
        {lines.map((k) => (
          <path key={k} d={path(get(report.series[k].net_per_1k))} stroke={COLOR[k]} className={`weekly__line${k === "platform" ? " is-platform" : ""}`} />
        ))}
      </svg>
      <ul className="weekly__legend small">
        {lines.map((k) => (
          <li key={k}>
            <span style={{ background: COLOR[k] }} /> {report.labels[k]}
          </li>
        ))}
      </ul>
    </section>
  );
}
