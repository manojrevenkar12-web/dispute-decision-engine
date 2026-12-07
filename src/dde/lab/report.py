"""README dashboard and console data, generated from results. Nothing is typed by hand."""

from __future__ import annotations

import json

from ..world.sim import ROOT, load_config

LABEL = {
    "fight_all": "Fight everything",
    "reason_code_rules": "Reason-code rules",
    "first_model": "First model",
    "platform": "**Platform**",
    "threshold_not_value": "Fight when p > 0.5, not when value > cost",
    "first_come_first_served": "First come, first served when the team is full",
    "leaky_features": "Features joined as of training time (leaky)",
    "all_resolved_labels": "Every resolved label, not only matured ones",
    "no_customer_history": "No customer history (no CE 3.0 check)",
    "no_calibration": "No calibration",
    "with_exploration": "Spend 5% of the team on exploration",
}
MAIN = ["fight_all", "reason_code_rules", "first_model", "platform"]


def f(x, d=0, pct=False, eur=False):
    if x is None:
        return "–"
    if pct:
        return f"{100 * x:.0f}%"
    if eur:
        return f"€{x:,.0f}"
    return f"{x:,.{d}f}"


ROWS = [
    ("Net recovered per 1,000 disputes (after €12 per fight)", "net_eur_per_1k", lambda v: f(v, eur=True)),
    ("Share of what perfect knowledge would earn", "share_of_oracle", lambda v: f(v, pct=True)),
    ("Disputes fought", "fight_rate", lambda v: f(v, pct=True)),
    ("Win rate on fought disputes", "win_rate_fought", lambda v: f(v, pct=True)),
    ("Chosen to fight but the team ran out of time, per 1,000", "missed_per_1k", lambda v: f(v, 0)),
    ("Worth fighting but not fought", "winnable_left_unfought", lambda v: f(v, pct=True)),
    ("Ops hours per 1,000 disputes", "ops_hours_per_1k", lambda v: f(v, 0)),
    ("Live AUC (every dispute, outcome known to the lab)", "live_auc", lambda v: f(v, 3)),
    ("Offline AUC minus live AUC", "offline_minus_live_auc", lambda v: f(v, 3)),
    ("Calibration error (ECE)", "live_ece", lambda v: f(v, 3)),
    ("Weeks to spot the issuer change, early-win monitor", "early_detect_weeks", lambda v: f(v, 1)),
    ("Weeks to spot it, waiting for matured outcomes", "matured_detect_weeks", lambda v: f(v, 1)),
    ("False alarms per year, early-win monitor", "early_false_alarms", lambda v: f(v, 1)),
]


def scoreboard(s: dict) -> str:
    out = ["| | Fight everything | Reason-code rules | First model | **Platform** |", "|---|--:|--:|--:|--:|"]
    for label, k, fmt in ROWS:
        out.append(f"| {label} | " + " | ".join(fmt(s[c][k]) for c in MAIN) + " |")
    return "\n".join(out)


def ablations(s: dict) -> str:
    cols = [
        ("Net € / 1k", "net_eur_per_1k", lambda v: f(v, eur=True)),
        ("vs platform", None, None),
        ("Fought", "fight_rate", lambda v: f(v, pct=True)),
        ("Live AUC", "live_auc", lambda v: f(v, 3)),
        ("Offline − live AUC", "offline_minus_live_auc", lambda v: f(v, 3)),
        ("ECE", "live_ece", lambda v: f(v, 3)),
        ("Early-monitor false alarms / yr", "early_false_alarms", lambda v: f(v, 1)),
    ]
    base = s["platform"]["net_eur_per_1k"]
    out = ["| Changed from the platform | " + " | ".join(c[0] for c in cols) + " |", "|---|" + "--:|" * len(cols)]
    for k in ["platform"] + [k for k in s if k not in MAIN]:
        cells = []
        for _, m, fmt in cols:
            if m is None:
                cells.append(f"{100 * (s[k]['net_eur_per_1k'] / base - 1):+.1f}%" if k != "platform" else "–")
            else:
                cells.append(fmt(s[k][m]))
        out.append(f"| {LABEL.get(k, k)} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def claims_table(claims: list[dict]) -> str:
    out = ["| | Claim (written before the held-out run) | Bar | Held-out value |", "|---|---|--:|--:|"]
    for c in claims:
        bar = f"≥ {c['min']:g}" if "min" in c else f"≤ {c['max']:g}"
        out.append(f"| {'✅' if c['held'] else '❌ missed'} | {c['text']} | {bar} | {c['value']:.3g} |")
    return "\n".join(out)


def render() -> None:
    res = ROOT / "results"
    dev = json.loads((res / "dev.json").read_text())
    hp = res / "heldout.json"
    held = json.loads(hp.read_text()) if hp.exists() else None
    src = held or dev
    s = src["summary"]
    cfg = load_config()
    claims = held["claims"] if held else []
    p, r, fm = s["platform"], s["reason_code_rules"], s["first_model"]
    tiles = {
        "net_platform": p["net_eur_per_1k"],
        "net_rules": r["net_eur_per_1k"],
        "x_rules": p["net_eur_per_1k"] / r["net_eur_per_1k"],
        "first_model_vs_rules": fm["net_eur_per_1k"] / r["net_eur_per_1k"],
        "share_of_oracle": p["share_of_oracle"],
        "early_weeks": p["early_detect_weeks"],
        "matured_weeks": p["matured_detect_weeks"],
        "threshold_loss": s["threshold_not_value"]["net_eur_per_1k"] / p["net_eur_per_1k"] - 1,
        "fifo_loss": s["first_come_first_served"]["net_eur_per_1k"] / p["net_eur_per_1k"] - 1,
    }
    per_year = cfg["disputes_per_week"] * 52 / 1000
    vals = {
        "SOURCE": f"held-out books {', '.join(map(str, src['seeds']))}" if held else f"dev books {', '.join(map(str, src['seeds']))} (held-out not run yet)",
        "SCOREBOARD": scoreboard(s),
        "ABLATIONS": ablations(s),
        "CLAIMS": claims_table(claims) if claims else "_Held-out not run yet._",
        "CLAIMS_HELD": f"{sum(c['held'] for c in claims)}/{len(claims)}" if claims else "–",
        "NET_P": f"€{tiles['net_platform']:,.0f}",
        "NET_R": f"€{tiles['net_rules']:,.0f}",
        "X_RULES": f"{tiles['x_rules']:.1f}×",
        "SHARE_ORACLE": f"{100 * tiles['share_of_oracle']:.0f}%",
        "YEAR_GAIN": f"€{(tiles['net_platform'] - tiles['net_rules']) * per_year / 1e6:.1f}M",
        "DISPUTES_YEAR": f"{cfg['disputes_per_week'] * 52:,}",
        "EARLY_WEEKS": f"{tiles['early_weeks']:.0f}" if tiles["early_weeks"] is not None else "–",
        "MATURED_WEEKS": f"{tiles['matured_weeks']:.0f}" if tiles["matured_weeks"] is not None else "–",
        "THRESHOLD_LOSS": f"{-100 * tiles['threshold_loss']:.0f}%",
        "FIFO_LOSS": f"{-100 * tiles['fifo_loss']:.0f}%",
        "FIRST_VS_RULES": f"{100 * tiles['first_model_vs_rules']:.0f}%",
        "DEV_HASH": dev["hash"],
    }
    text = (ROOT / "docs" / "README.template.md").read_text()
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", v)
    (ROOT / "README.md").write_text(text)

    first = src["worlds"][0]
    report = {
        "source": "heldout" if held else "dev",
        "seeds": src["seeds"],
        "labels": {k: v.replace("**", "") for k, v in LABEL.items()},
        "summary": {k: {m: s[k][m] for _, m, _ in ROWS} for k in s},
        "claims": [{k: c[k] for k in ("id", "text", "held", "value", *(x for x in ("min", "max") if x in c))} for c in claims],
        "series": first.get("series", {}),
        "tiles": tiles,
        "drift": cfg["drift"],
        "history_weeks": cfg["history_weeks"],
    }
    out = ROOT / "web" / "public" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
