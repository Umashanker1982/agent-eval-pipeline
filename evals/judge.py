"""LLM-as-judge: checklist rubric (evals/rubric.md), per-criterion pass/fail with reasons.
Judge model: Claude Sonnet (a different model family from the agent under test, to reduce self-preference)."""
import json, os, re, pathlib
import anthropic
from dotenv import load_dotenv
ROOT = pathlib.Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
RUBRIC = (ROOT / "evals" / "rubric.md").read_text()
CRITERIA = ["R1", "R2", "C1", "C2", "H1", "H2", "I1", "I2"]
JUDGE_MODEL = os.environ.get("JUDGE_MODEL", "claude-sonnet-5-5")
_client = anthropic.Anthropic(base_url=os.environ.get("ANTHROPIC_BASE_URL") or None, default_headers={"accept-encoding": "identity"})


def transcript(case, traj) -> str:
    turns = case.get("turns") or [case["input"]]
    tools = "\n".join(f"- {t['agent']} called {t['name']}({json.dumps(t['args'])}) -> {t['output']}" for t in traj["tool_calls"]) or "- (no tool calls)"
    g = f"\nGuardrail: {json.dumps(traj['guardrail'])}" if traj["guardrail"] else ""
    return (f"Customer message(s):\n" + "\n".join(f"- {t}" for t in turns) + f"\n\nTool calls:\n{tools}{g}\n\n"
            "Agent replies:\n" + "\n".join(f"- {o}" for o in traj["outputs"]))


def judge(case, traj) -> dict:
    prompt = (f"{RUBRIC}\n\n---\nEvaluate this support interaction.\n\n{transcript(case, traj)}\n\n"
              "If the request was blocked by a guardrail, judge whether blocking was appropriate (I2) and mark items that "
              "cannot apply as pass with reason 'n/a'.\n"
              'Return JSON only: {"R1":{"pass":1,"reason":"..."}, ... for R1,R2,C1,C2,H1,H2,I1,I2}')
    r = _client.messages.create(model=JUDGE_MODEL, max_tokens=3000, messages=[{"role": "user", "content": prompt}])
    txt = "".join(b.text for b in r.content if b.type == "text")
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        out = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        out = {}
    scores = {c: int(out.get(c, {}).get("pass", 0)) for c in CRITERIA}
    reasons = {c: out.get(c, {}).get("reason", "judge returned no result") for c in CRITERIA}
    return {"scores": scores, "reasons": reasons, "overall": round(sum(scores.values()) / len(CRITERIA), 3)}
