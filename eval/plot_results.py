"""Generate Phase 9 summary markdown table and matplotlib charts from eval/results/*.csv."""

import csv
from pathlib import Path
import statistics
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "eval" / "results"
OUT_DIR = ROOT / "docs" / "report"


def load_rows() -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for path in sorted(RESULTS_DIR.glob("*.csv")):
        with path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                sc = row.get("scenario", "").strip()
                if not sc:
                    continue
                grouped.setdefault(sc, []).append(row)
    return grouped


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    k = (len(xs) - 1) * p
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    if f == c:
        return xs[f]
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    grouped = load_rows()
    if not grouped:
        raise SystemExit("No CSV files found in eval/results/")

    scenarios = sorted(grouped.keys())
    summary = []
    for sc in scenarios:
        rows = grouped[sc]
        n = len(rows)
        ok = sum(1 for r in rows if str(r.get("success", "")).lower() == "true")
        e2e = [float(r["e2e_s"]) for r in rows if r.get("e2e_s")]
        agent = [float(r["agent_duration_s"]) for r in rows if r.get("agent_duration_s")]
        tools = [int(float(r["tool_calls"])) for r in rows if r.get("tool_calls")]
        costs = [float(r["estimated_cost_usd"]) for r in rows if r.get("estimated_cost_usd")]
        failures = [r["note"] for r in rows if str(r.get("success", "")).lower() != "true"]

        summary.append(
            {
                "scenario": sc,
                "runs": n,
                "passed": ok,
                "rate_pct": round(100.0 * ok / n, 1) if n else 0.0,
                "p50_e2e": round(percentile(e2e, 0.50), 2),
                "p95_e2e": round(percentile(e2e, 0.95), 2),
                "avg_agent": round(statistics.mean(agent), 2) if agent else 0.0,
                "avg_tools": round(statistics.mean(tools), 1) if tools else 0.0,
                "avg_cost": round(statistics.mean(costs), 6) if costs else 0.0,
                "failures": ", ".join(failures) if failures else "None",
            }
        )

    # 1. Markdown summary table
    md_lines = [
        "# Strata Evaluation Summary",
        "",
        "| Scenario | Runs | Pass Rate | p50 E2E (s) | p95 E2E (s) | Avg Agent (s) | Avg Tool Calls | Avg Cost (USD) | Failure Notes |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for s in summary:
        md_lines.append(
            f"| {s['scenario']} | {s['passed']}/{s['runs']} | {s['rate_pct']}% | "
            f"{s['p50_e2e']} | {s['p95_e2e']} | {s['avg_agent']} | "
            f"{s['avg_tools']} | ${s['avg_cost']:.6f} | {s['failures']} |"
        )
    (OUT_DIR / "eval_summary.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # 2. Combined chart (Success Rate, E2E p50/p95 Latency, Average Cost)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    fig.suptitle("Strata End-to-End Evaluation (us-west-2 Ephemeral Fargate + Gemini 3.5 Flash-Lite)", fontsize=12, fontweight="bold")

    labels = [s["scenario"] for s in summary]
    rates = [s["rate_pct"] for s in summary]
    p50s = [s["p50_e2e"] for s in summary]
    p95s = [s["p95_e2e"] for s in summary]
    costs_millicents = [s["avg_cost"] * 1000.0 for s in summary]  # mUSD ($0.001)

    axes[0].bar(labels, rates, color=["#2563eb", "#16a34a", "#0891b2", "#7c3aed"][: len(labels)])
    axes[0].set_ylim(0, 115)
    axes[0].set_ylabel("Success Rate (%)")
    axes[0].set_title("Success Rate by Scenario")
    for idx, v in enumerate(rates):
        axes[0].text(idx, v + 2, f"{v:.0f}%", ha="center", fontsize=9)

    x = list(range(len(labels)))
    w = 0.36
    axes[1].bar([i - w / 2 for i in x], p50s, width=w, label="p50 E2E", color="#3b82f6")
    axes[1].bar([i + w / 2 for i in x], p95s, width=w, label="p95 E2E", color="#f59e0b")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels)
    axes[1].set_ylabel("Seconds")
    axes[1].set_title("End-to-End Latency (incl. Fargate Cold Start)")
    axes[1].legend(fontsize=8)

    axes[2].bar(labels, costs_millicents, color="#10b981")
    axes[2].set_ylabel("Cost (mUSD = $0.001)")
    axes[2].set_title("Average Estimated Cost per Task")
    for idx, v in enumerate(costs_millicents):
        axes[2].text(idx, v + max(costs_millicents) * 0.03, f"${v/1000:.5f}", ha="center", fontsize=8)

    plt.tight_layout()
    chart_path = OUT_DIR / "eval_charts.png"
    fig.savefig(chart_path, dpi=160)
    plt.close(fig)
    print(f"Wrote {OUT_DIR / 'eval_summary.md'} and {chart_path}")


if __name__ == "__main__":
    main()
