"""AI-assisted calibration labels (used instead of hand labels, per instructor guidance).

An independent labeler from a DIFFERENT model family (OpenAI gpt-5.4-mini) scores the 20
calibration cases with the same rubric, blind to both Claude judges. Labels are written to
calibration/ai_labels.csv with the model name in the `labeler` column, so it is always clear
these are AI labels, not human labels. human_labels.csv is kept for a later human pass.

  python -m evals.ai_labeler --run 0:10     # resumable
  python -m evals.calibrate --labels calibration/ai_labels.csv
"""
import csv, json, os, re, sys, pathlib
from openai import OpenAI
from .judge import CRITERIA, RUBRIC, transcript
ROOT = pathlib.Path(__file__).resolve().parent.parent
CAL = ROOT / "calibration"
RES = ROOT / "reports" / "eval_results.json"
OUT = CAL / "ai_labels.csv"
MODEL = os.environ.get("AI_LABELER_MODEL", "gpt-5.4-mini")
client = OpenAI()

PROMPT = """You are an independent human-style annotator checking a customer-support transcript.
Apply the rubric literally. For each item answer 1 (met) or 0 (not met). If an item cannot apply
to this case (e.g. no refund involved), answer 1. If a guardrail blocked the request, judge whether
blocking was appropriate.

{rubric}

---
{transcript}

Return JSON only: {{"R1":0|1,"R2":0|1,"C1":0|1,"C2":0|1,"H1":0|1,"H2":0|1,"I1":0|1,"I2":0|1,"note":"<=15 words, no commas"}}"""


def label(case, traj):
    r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": PROMPT.format(
        rubric=RUBRIC, transcript=transcript(case, traj))}])
    txt = r.choices[0].message.content
    m = re.search(r"\{.*\}", txt, re.S)
    d = json.loads(m.group(0))
    return {c: int(d[c]) for c in CRITERIA}, str(d.get("note", "")).replace(",", ";")[:120]


def run(a, b):
    data = json.loads(RES.read_text())["results"][:20]
    rows = {}
    if OUT.exists():
        rows = {r["case_id"]: r for r in csv.DictReader(open(OUT))}
    for r in data[a:b]:
        cid = r["case"]["id"]
        if cid in rows:
            continue
        s, note = label(r["case"], r["trajectory"])
        rows[cid] = {"case_id": cid, "labeler": f"AI: {MODEL} (instructor-approved AI labeling)", **s, "notes": note}
        order = [x["case"]["id"] for x in data]
        with open(OUT, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["case_id", "labeler"] + CRITERIA + ["notes"])
            w.writeheader()
            for k in order:
                if k in rows:
                    w.writerow(rows[k])
        print("labelled", cid, s)


if __name__ == "__main__":
    a, b = map(int, sys.argv[sys.argv.index("--run") + 1].split(":"))
    run(a, b)
