import { MAIN, type Report } from "../../data/types";
import { eur, fmt } from "../../ui/format";
import "./levers.css";

/** Each ablation changes one thing from the platform: what it does to the money and to the model's honesty. */
export function Levers({ report }: { report: Report }) {
  const base = report.summary.platform.net_eur_per_1k ?? 1;
  const rows = Object.keys(report.summary).filter((k) => !MAIN.includes(k));
  if (!rows.length) return null;
  const sorted = [...rows].sort((a, b) => (report.summary[a].net_eur_per_1k ?? 0) - (report.summary[b].net_eur_per_1k ?? 0));
  return (
    <section className="levers" aria-labelledby="levers-title">
      <h2 id="levers-title">What each piece is worth</h2>
      <p className="muted">Each row changes one thing from the platform. Some cost money; some cost honesty, which shows up in calibration and false alarms instead.</p>
      <table>
        <thead>
          <tr>
            <th>Changed from the platform</th>
            <th className="num">Net per 1,000</th>
            <th className="num">vs platform</th>
            <th className="num">Calibration error</th>
            <th className="num">False alarms / yr</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((k) => {
            const m = report.summary[k];
            const d = (m.net_eur_per_1k ?? 0) / base - 1;
            return (
              <tr key={k}>
                <td>{report.labels[k] ?? k}</td>
                <td className="num">{eur(m.net_eur_per_1k)}</td>
                <td className={`num${d < -0.05 ? " levers__bad" : ""}`}>{`${d >= 0 ? "+" : ""}${(100 * d).toFixed(1)}%`}</td>
                <td className={`num${(m.live_ece ?? 0) > 0.08 ? " levers__bad" : ""}`}>{fmt(m.live_ece, 3)}</td>
                <td className={`num${(m.early_false_alarms ?? 0) > 30 ? " levers__bad" : ""}`}>{fmt(m.early_false_alarms, 0)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
