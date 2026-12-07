import type { Report } from "../../data/types";
import { pct } from "../../ui/format";
import "./categories.css";

const NICE: Record<string, string> = {
  fraudulent: "Fraudulent",
  unrecognized: "Unrecognised",
  product_service_not_received: "Not received",
  not_as_described: "Not as described",
  canceled_recurring: "Cancelled recurring",
  credit_not_issued: "Credit not issued",
  duplicate: "Duplicate",
};

/** Share of each reason code fought: the rules, the platform, and perfect knowledge. */
export function Categories({ report }: { report: Report }) {
  const p = report.series.platform?.by_category;
  const r = report.series.reason_code_rules?.by_category;
  if (!p || !r) return null;
  return (
    <section className="cats" aria-labelledby="cats-title">
      <h2 id="cats-title">Which disputes get fought</h2>
      <p className="muted small">Share of each reason code fought. The rules fight whole reason codes; the platform fights the disputes inside each code that are worth it.</p>
      <table>
        <thead>
          <tr>
            <th>Reason code</th>
            <th className="num">Rules</th>
            <th className="num">Platform</th>
            <th className="num">Perfect knowledge</th>
          </tr>
        </thead>
        <tbody>
          {Object.keys(p).map((c) => (
            <tr key={c}>
              <td>{NICE[c] ?? c}</td>
              <td className="num">{pct(r[c].fight_rate, 0)}</td>
              <td className="num cats__p">{pct(p[c].fight_rate, 0)}</td>
              <td className="num muted">{pct(p[c].oracle_fight_rate, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
