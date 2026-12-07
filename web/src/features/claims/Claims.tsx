import type { Claim } from "../../data/types";
import "./claims.css";

export function Claims({ claims }: { claims: Claim[] }) {
  if (!claims.length) {
    return (
      <section className="claims">
        <h2>Claims</h2>
        <p className="muted">
          The held-out run has not happened yet. Claims are checked once, after
          they are committed.
        </p>
      </section>
    );
  }
  const held = claims.filter((c) => c.held).length;
  return (
    <section className="claims" aria-labelledby="claims-title">
      <h2 id="claims-title">
        Claims: {held} of {claims.length} held
      </h2>
      <p className="muted">
        Written from the dev worlds and committed before the held-out worlds ran
        once.
      </p>
      <ul className="claims__list">
        {claims.map((c) => (
          <li key={c.id} className={`claim ${c.held ? "held" : "missed"}`}>
            <span className="claim__mark">{c.held ? "held" : "missed"}</span>
            <span>
              {c.text}
              <span className="small muted">
                {" "}
                · {c.min !== undefined ? `≥ ${c.min}` : `≤ ${c.max}`}, got{" "}
                {c.value.toPrecision(3)}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
