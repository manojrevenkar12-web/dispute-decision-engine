import { useReport } from "./data/useReport";
import { Value } from "./features/value/Value";
import { Weekly } from "./features/weekly/Weekly";
import { Calibration } from "./features/calibration/Calibration";
import { Categories } from "./features/categories/Categories";
import { Levers } from "./features/levers/Levers";
import { Claims } from "./features/claims/Claims";
import { eur } from "./ui/format";
import "./app.css";

export default function App() {
  const { state, reload } = useReport();
  const t = state.status === "ready" ? state.report.tiles : null;
  return (
    <main className="page">
      <header className="masthead">
        <p className="masthead__kicker">Chargebacks: fight or accept</p>
        <h1>{t ? `${(t.x_rules ?? 0).toFixed(1)}× the money back from the same disputes.` : "Which chargebacks are worth fighting?"}</h1>
        {t && (
          <p className="lede">
            Fight a dispute when its win chance times its amount beats the cost, and fight the most valuable first when the team is full. That
            recovers {eur(t.net_platform)} per 1,000 disputes against {eur(t.net_rules)} for reason-code rules.
          </p>
        )}
      </header>
      {state.status === "loading" && (
        <div className="skeleton" role="status" aria-label="Loading results">
          <div />
          <div />
        </div>
      )}
      {state.status === "error" && (
        <div className="error" role="alert">
          <p>The results could not be loaded. {state.message}</p>
          <button onClick={reload}>Try again</button>
        </div>
      )}
      {state.status === "ready" && (
        <>
          <Value report={state.report} />
          <Weekly report={state.report} />
          <div className="pair">
            <Calibration report={state.report} />
            <Categories report={state.report} />
          </div>
          <Levers report={state.report} />
          <Claims claims={state.report.claims} />
        </>
      )}
    </main>
  );
}
