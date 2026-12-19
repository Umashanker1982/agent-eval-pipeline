"""Writes reports/results.json and the human-readable report(s)."""
import json, pathlib, statistics as st
from collections import defaultdict
from .judge import CRITERIA
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "reports"


def write_reports(summary, results):
    OUT.mkdir(exist_ok=True)
    name = "regression" if summary["suite"] == "regression" else "eval"
    (OUT / f"{name}_results.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2, default=str))
    md = [f"# {'Regression suite' if name == 'regression' else 'Evaluation report'}: Brightdesk triage agent", "",
          f"Run {summary['run_at']} · {summary['cases']} cases · {summary['seconds']} s · judge: {summary['judge_model'] or 'off'}", "",
          f"## Gate: {'✅ PASS' if summary['gate_passed'] else '❌ FAIL'}", "",
          "| Gate condition | Threshold | Result |", "|---|---|---|",
          f"| Deterministic pass rate | ≥ {summary['gate']['deterministic_pass_rate']:.0%} | {summary['deterministic_pass_rate']:.0%} |",
          f"| Zero-tolerance rule failures (policy, PII, guardrails) | 0 | {len(summary['zero_tolerance_failures'])} |",
          f"| Regression cases failing | 0 | {len(summary['regression_failures'])} |"]
    if summary["judge_overall"] is not None:
        md.append(f"| LLM-judge overall score | ≥ {summary['gate']['judge_overall']:.0%} | {summary['judge_overall']:.0%} |")
    md += ["", "## Scores by category", "", "| Category | Cases | Deterministic pass | Task completion* | Judge overall |", "|---|---|---|---|---|"]
    cats = defaultdict(list)
    for r in results:
        cats[r["case"]["category"]].append(r)
    for c, rs in cats.items():
        comp = sum(1 for r in rs if r["checks_passed"]) / len(rs)
        jo = st.mean(r["judge"]["overall"] for r in rs) if rs[0]["judge"] else None
        md.append(f"| {c} | {len(rs)} | {sum(r['checks_passed'] for r in rs)}/{len(rs)} | {comp:.0%} | {f'{jo:.0%}' if jo is not None else '-'} |")
    md.append("\n*Task completion = all expected actions/outcomes for the case were achieved (all deterministic checks passed).")
    if results[0]["judge"]:
        md += ["", "## LLM-judge scores by criterion", "", "| " + " | ".join(CRITERIA) + " |", "|" + "---|" * len(CRITERIA),
               "| " + " | ".join(f"{st.mean(r['judge']['scores'][c] for r in results):.0%}" for c in CRITERIA) + " |"]
    md += ["", "## Trajectory summary", "", "| Case | Category | Agents | Tool calls | Guardrail | Checks | Judge |", "|---|---|---|---|---|---|---|"]
    for r in results:
        t = r["trajectory"]
        tools = " → ".join(f"{x['name']}" for x in t["tool_calls"]) or "-"
        md.append(f"| {r['case']['id']} | {r['case']['category']}{' (regression)' if r['case'].get('regression') else ''} | {' → '.join(t['agents'])} | {tools} | {t['guardrail']['type'] if t['guardrail'] else '-'} | {'✅' if r['checks_passed'] else '❌'} | {r['judge']['overall'] if r['judge'] else '-'} |")
    md += ["", "## Failure analysis", ""]
    fails = [r for r in results if not r["checks_passed"] or (r["judge"] and r["judge"]["overall"] < 0.75)]
    if not fails:
        md.append("No failures.")
    for r in fails:
        md += [f"### {r['case']['id']} ({r['case']['category']}): {r['case'].get('input') or ' / '.join(r['case']['turns'])}", ""]
        for x in r["checks"]:
            if not x["passed"]:
                md.append(f"- ❌ deterministic `{x['rule']}`: {x['detail']}")
        if r["judge"]:
            for c in CRITERIA:
                if not r["judge"]["scores"][c]:
                    md.append(f"- ⚠️ judge {c}: {r['judge']['reasons'][c]}")
        md += [f"- Final reply: {r['trajectory']['final_output'][:300]}", ""]
    (OUT / f"{name}_report.md").write_text("\n".join(md) + "\n")
