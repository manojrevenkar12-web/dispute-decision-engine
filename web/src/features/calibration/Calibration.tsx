import { COLOR, type Report } from "../../data/types";
import "./calibration.css";

const S = 260;
const P = 34;

/** Predicted against actual win rate, by decile of prediction, on every dispute of the year. */
export function Calibration({ report }: { report: Report }) {
  const lines = ["first_model", "platform"].filter((k) => report.series[k]?.calibration);
  if (!lines.length) return null;
  const s = (v: number) => P + v * (S - P - 8);
  const sy = (v: number) => S - P - v * (S - P - 8);
  return (
    <section className="calib" aria-labelledby="calib-title">
      <h2 id="calib-title">Does 60% mean 60%?</h2>
      <p className="muted small">Predicted win chance against what happened, in tenths of each model's predictions. On the diagonal is honest.</p>
      <svg viewBox={`0 0 ${S} ${S}`} className="calib__svg" role="img" aria-label="Calibration of the first model and the platform">
        <line x1={s(0)} y1={sy(0)} x2={s(1)} y2={sy(1)} className="calib__diag" />
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <text x={s(t)} y={S - 14} textAnchor={t === 0 ? "start" : t === 1 ? "end" : "middle"} className="calib__tick">{Math.round(t * 100)}%</text>
            <text x={P - 6} y={sy(t) + 4} textAnchor="end" className="calib__tick">{Math.round(t * 100)}%</text>
          </g>
        ))}
        {lines.map((k) => (
          <g key={k}>
            <path d={report.series[k].calibration!.map(([p, y], i) => `${i ? "L" : "M"}${s(p)},${sy(y)}`).join("")} stroke={COLOR[k]} className="calib__line" />
            {report.series[k].calibration!.map(([p, y], i) => (
              <circle key={i} cx={s(p)} cy={sy(y)} r={3} fill={COLOR[k]} />
            ))}
          </g>
        ))}
      </svg>
      <ul className="calib__legend small">
        {lines.map((k) => (
          <li key={k}>
            <span style={{ background: COLOR[k] }} /> {report.labels[k]} · ECE {report.summary[k].live_ece?.toFixed(3)}
          </li>
        ))}
      </ul>
    </section>
  );
}
