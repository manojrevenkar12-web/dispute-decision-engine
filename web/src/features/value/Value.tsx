import { motion, useReducedMotion } from "framer-motion";
import { COLOR, MAIN, type Report } from "../../data/types";
import { eur, pct } from "../../ui/format";
import "./value.css";

/** The hero: net money recovered per 1,000 disputes, against what perfect knowledge would earn. */
export function Value({ report }: { report: Report }) {
  const reduce = useReducedMotion();
  const vals = MAIN.map((k) => report.summary[k].net_eur_per_1k ?? 0);
  const oracle = (report.summary.platform.net_eur_per_1k ?? 0) / (report.summary.platform.share_of_oracle ?? 1);
  const max = Math.max(oracle, ...vals);
  return (
    <section className="value" aria-labelledby="value-title">
      <h2 id="value-title" className="visually-hidden">Net recovered per 1,000 disputes</h2>
      <ol className="value__bars">
        {MAIN.map((k, i) => {
          const m = report.summary[k];
          return (
            <li key={k} className={`value__row${k === "platform" ? " is-platform" : ""}`}>
              <span className="value__name">{report.labels[k]}</span>
              <span className="value__track" aria-hidden="true">
                <motion.span
                  className="value__fill"
                  style={{ background: COLOR[k], transformOrigin: "left" }}
                  initial={reduce ? false : { scaleX: 0 }}
                  animate={{ scaleX: Math.max((m.net_eur_per_1k ?? 0) / max, 0.004) }}
                  transition={{ duration: 0.5, delay: 0.07 * i, ease: [0.2, 0, 0, 1] }}
                />
                <span className="value__oracle" style={{ left: `${(oracle / max) * 100}%` }} />
              </span>
              <span className="value__num">
                <strong>{eur(m.net_eur_per_1k)}</strong>
              </span>
              <span className="value__share small muted">{pct(m.share_of_oracle, 0)} of perfect knowledge</span>
            </li>
          );
        })}
      </ol>
      <p className="small muted">
        Net money recovered per 1,000 disputes after €12 for each one fought, over a year of decisions, with the ops team able to fight 30% of a
        normal week. The black tick is what a decision-maker who knew every dispute's true win chance would earn with the same team. Average over the{" "}
        {report.source === "heldout" ? "held-out" : "dev"} books {report.seeds.join(", ")}.
      </p>
    </section>
  );
}
