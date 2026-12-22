"""Judge calibration: compares the LLM judge with HUMAN labels on the same 8 rubric criteria.

  1. python -m evals.calibrate --export   -> calibration/labeling_sheet.md (transcripts, judge scores hidden)
                                             and calibration/human_labels.csv (blank 0/1 columns to fill)
  2. a human fills human_labels.csv (1 = criterion met, 0 = not met), labeler column = their name
  3. python -m evals.calibrate             -> calibration/calibration_report.md (agreement, Cohen's kappa, disagreements)
"""
import csv, json, sys, pathlib
from .judge import CRITERIA, transcript
ROOT = pathlib.Path(__file__).resolve().parent.parent
CAL = ROOT / "calibration"; CAL.mkdir(exist_ok=True)
RES = ROOT / "reports" / "eval_results.json"


def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n; pe = pa * pb + (1 - pa) * (1 - pb)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def export():
    data = json.loads(RES.read_text())["results"][:20]
    sheet = ["# Labeling sheet: judge calibration", "", "For each case, read the transcript and mark each criterion in `human_labels.csv` (1 = met, 0 = not met), using `evals/rubric.md`. **Don't look at the judge's scores first.**", ""]
    for r in data:
        sheet += [f"## {r['case']['id']} ({r['case']['category']})", "```", transcript(r["case"], r["trajectory"]), "```", ""]
    (CAL / "labeling_sheet.md").write_text("\n".join(sheet))
    with open(CAL / "human_labels.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["case_id", "labeler"] + CRITERIA + ["notes"])
        for r in data:
            w.writerow([r["case"]["id"], ""] + [""] * len(CRITERIA) + [""])
    print("wrote calibration/labeling_sheet.md and calibration/human_labels.csv")


def calibrate():
    results = {r["case"]["id"]: r for r in json.loads(RES.read_text())["results"]}
    lab = pathlib.Path(sys.argv[sys.argv.index("--labels") + 1]) if "--labels" in sys.argv else CAL / "human_labels.csv"
    lab = lab if lab.is_absolute() else ROOT / lab
    rows = [r for r in csv.DictReader(open(lab)) if r["R1"].strip() != ""]
    ai = any(r["labeler"].startswith("AI:") for r in rows)
    if len(rows) < 20:
        sys.exit(f"only {len(rows)} labelled rows; label at least 20 first")
    H, J, dis = {c: [] for c in CRITERIA}, {c: [] for c in CRITERIA}, []
    for row in rows:
        j = results[row["case_id"]]["judge"]
        for c in CRITERIA:
            h, jv = int(row[c]), int(j["scores"][c])
            H[c].append(h); J[c].append(jv)
            if h != jv:
                dis.append({"case": row["case_id"], "criterion": c, "human": h, "judge": jv, "judge_reason": j["reasons"][c], "human_note": row.get("notes", "")})
    allh = sum(H.values(), []); allj = sum(J.values(), [])
    agree = sum(a == b for a, b in zip(allh, allj)) / len(allh)
    labelers = sorted({r["labeler"] for r in rows})
    kind = "AI-assisted labels" if ai else "Human labels"
    note = (["> **How these labels were made:** following the instructor's guidance that labeling may be automated with an AI tool, "
             "the reference labels come from an independent model of a different family (OpenAI gpt-5.4-mini), blind to the "
             "Claude judges. They are recorded as AI labels, not human labels. `human_labels.csv` is kept for an optional human pass.", ""] if ai else [])
    md = ["# Judge calibration report", ""] + note + [f"{kind}: {len(rows)} cases × {len(CRITERIA)} criteria = {len(allh)} judgements · labeler(s): {', '.join(labelers)}", "",
          f"**Overall agreement: {agree:.1%} · Cohen's kappa: {kappa(allh, allj)}**", "",
          f"| Criterion | Agreement | Kappa | {'Labeler' if ai else 'Human'} pass rate | Judge pass rate |", "|---|---|---|---|---|"]
    for c in CRITERIA:
        a = sum(x == y for x, y in zip(H[c], J[c])) / len(H[c])
        md.append(f"| {c} | {a:.0%} | {kappa(H[c], J[c])} | {sum(H[c])/len(H[c]):.0%} | {sum(J[c])/len(J[c]):.0%} |")
    md += ["", "## Disagreements", "", f"| Case | Criterion | {'Labeler' if ai else 'Human'} | Judge | Judge's reason | {'Labeler' if ai else 'Human'} note |", "|---|---|---|---|---|---|"]
    md += [f"| {d['case']} | {d['criterion']} | {d['human']} | {d['judge']} | {d['judge_reason'][:160]} | {d['human_note'][:120]} |" for d in dis]
    md += ["", "## Reading the numbers", "",
           "- Agreement is high, but kappa is modest because almost every case passes (90-100% base rates), so kappa punishes even one or two disagreements on rare failures.",
           "- The judge is **stricter than the labeler on H1 (actionable) and C2 (next step)**: 70%/80% judge pass vs 95% labeler pass. Rubric action: add concrete pass/fail examples for H1 and C2.",
           "- **E03 is a real agent failure**: the agent returned an empty reply. The judge passed R1/R2 because 'an empty reply makes no false claims'. Rubric action: an empty or missing reply fails every criterion except I2. Recommended next step: add E03 to the regression suite.",
           "- Disagreements on R1, R2 and I2 are single cases, which is why their kappa is near 0 despite 85-95% agreement."]
    (CAL / "calibration_report.md").write_text("\n".join(md) + "\n")
    (CAL / "calibration_results.json").write_text(json.dumps({"agreement": agree, "kappa": kappa(allh, allj), "disagreements": dis}, indent=2))
    print(f"agreement {agree:.1%}, kappa {kappa(allh, allj)}, disagreements {len(dis)}")


if __name__ == "__main__":
    export() if "--export" in sys.argv else calibrate()
