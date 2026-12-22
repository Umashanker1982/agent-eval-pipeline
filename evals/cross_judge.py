"""Automated cross-check of the LLM judge (NOT a substitute for human calibration).

A second, independent judge model (Claude Opus 5.5) re-scores the same 20 calibration cases
with the same rubric, blind to the primary judge's scores. Agreement between the two judges
shows how stable the rubric is; disagreements show which criteria are ambiguous and should be
prioritised when the human labels are added (python -m evals.calibrate).

  python -m evals.cross_judge --run 0:5      # resumable: scores cases 0-4, cached in calibration/
  python -m evals.cross_judge --report        # writes calibration/cross_judge_report.md
"""
import json, os, sys, pathlib
os.environ["JUDGE_MODEL"] = os.environ.get("CROSS_JUDGE_MODEL", "claude-opus-5-5")
from . import judge as J
from .calibrate import kappa
ROOT = pathlib.Path(__file__).resolve().parent.parent
CAL = ROOT / "calibration"
CACHE = CAL / "cross_judge_scores.json"
RES = ROOT / "reports" / "eval_results.json"


def run(a, b):
    data = json.loads(RES.read_text())["results"][:20]
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    for r in data[a:b]:
        cid = r["case"]["id"]
        if cid in cache:
            continue
        cache[cid] = J.judge(r["case"], r["trajectory"])
        CACHE.write_text(json.dumps(cache, indent=2))
        print("scored", cid, cache[cid]["overall"])


def report():
    data = {r["case"]["id"]: r for r in json.loads(RES.read_text())["results"][:20]}
    cache = json.loads(CACHE.read_text())
    A, B, dis = [], [], []
    per = {c: ([], []) for c in J.CRITERIA}
    for cid, r in data.items():
        if cid not in cache:
            continue
        for c in J.CRITERIA:
            p, s = int(r["judge"]["scores"][c]), int(cache[cid]["scores"][c])
            A.append(p); B.append(s); per[c][0].append(p); per[c][1].append(s)
            if p != s:
                dis.append((cid, c, p, s, cache[cid]["reasons"][c]))
    agree = sum(x == y for x, y in zip(A, B)) / len(A)
    md = ["# Judge cross-check: primary judge (Sonnet 5.5) vs independent judge (Opus 5.5)", "",
          "> Automated consistency check only. It does **not** replace human calibration: both scorers are LLMs. "
          "Human labels are still collected in `human_labels.csv` and compared with `python -m evals.calibrate`.", "",
          f"Cases: {len(A)//len(J.CRITERIA)} × {len(J.CRITERIA)} criteria = {len(A)} judgements", "",
          f"**Overall agreement: {agree:.1%} · Cohen's kappa: {kappa(A, B)}**", "",
          "| Criterion | Agreement | Kappa | Sonnet pass rate | Opus pass rate |", "|---|---|---|---|---|"]
    for c in J.CRITERIA:
        p, s = per[c]
        md.append(f"| {c} | {sum(x == y for x, y in zip(p, s))/len(p):.0%} | {kappa(p, s)} | {sum(p)/len(p):.0%} | {sum(s)/len(s):.0%} |")
    md += ["", "## Disagreements (label these first when doing the human pass)", "",
           "| Case | Criterion | Sonnet | Opus | Opus reason |", "|---|---|---|---|---|"]
    md += [f"| {d[0]} | {d[1]} | {d[2]} | {d[3]} | {d[4][:160]} |" for d in dis]
    (CAL / "cross_judge_report.md").write_text("\n".join(md) + "\n")
    print(f"agreement {agree:.1%}, kappa {kappa(A, B)}, disagreements {len(dis)}")


if __name__ == "__main__":
    if "--run" in sys.argv:
        a, b = map(int, sys.argv[sys.argv.index("--run") + 1].split(":"))
        run(a, b)
    else:
        report()
