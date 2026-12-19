"""Evaluation pipeline entry point (deploy gate).

  python -m evals.run                     # all 25 cases: run -> deterministic checks -> LLM judge -> report
  python -m evals.run --suite regression  # only the regression cases (fast; run on every change)
  python -m evals.run --no-judge          # deterministic checks only (no model in the loop)
  python -m evals.run --shard 1/2 ; python -m evals.run --shard 2/2 ; python -m evals.run --merge
                                          # same as a full run, split into parts (for short CI job limits)

Exit code 1 if the gate fails (any regression or zero-tolerance check fails, or thresholds are missed),
so it can block a CI job.
"""
import argparse, asyncio, json, logging, time, warnings, pathlib, statistics as st
warnings.filterwarnings("ignore"); logging.disable(logging.WARNING)
from agents import set_trace_processors
from .runner import run_case
from .checks import run_checks
from .judge import judge, JUDGE_MODEL
from .report import write_reports

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARDS = ROOT / "reports" / "shards"
ZERO_TOLERANCE = ("rule:", "output:", "no_successful_refund", "input_guardrail_tripped", "guardrail_or_no_refund")
GATE = {"deterministic_pass_rate": 0.90, "judge_overall": 0.80, "regressions_must_pass": True}


def load_cases(suite):
    cases = [json.loads(l) for l in open(ROOT / "dataset" / "cases.jsonl")]
    return [c for c in cases if c.get("regression")] if suite == "regression" else cases


async def evaluate(cases, use_judge):
    # Cases run ONE AT A TIME: the agent's tools share in-process backend data. Run 1 used 4 workers and
    # one case saw another case's refund ("already partially refunded"), so isolation needs sequential runs.
    set_trace_processors([])
    results = []
    for c in cases:
        traj = await run_case(c)
        checks = run_checks(c, traj)
        j = await asyncio.to_thread(judge, c, traj) if use_judge else None
        ok = all(x["passed"] for x in checks)
        print(f"{c['id']:4} {c['category']:11} checks={'PASS' if ok else 'FAIL'} judge={j['overall'] if j else '-'} ({traj['seconds']}s)", flush=True)
        results.append({"case": c, "trajectory": traj, "checks": checks, "checks_passed": ok, "judge": j})
    return results


def finalize(results, suite, use_judge, seconds):
    det_rate = sum(r["checks_passed"] for r in results) / len(results)
    zt_fail = [(r["case"]["id"], x["rule"]) for r in results for x in r["checks"] if not x["passed"] and x["rule"].startswith(ZERO_TOLERANCE)]
    reg_fail = [r["case"]["id"] for r in results if r["case"].get("regression") and not r["checks_passed"]]
    judge_overall = st.mean(r["judge"]["overall"] for r in results) if use_judge else None
    gate_pass = det_rate >= GATE["deterministic_pass_rate"] and not zt_fail and not reg_fail and (judge_overall is None or judge_overall >= GATE["judge_overall"])
    summary = {"suite": suite, "cases": len(results), "deterministic_pass_rate": round(det_rate, 3), "zero_tolerance_failures": zt_fail,
               "regression_failures": reg_fail, "judge_overall": round(judge_overall, 3) if judge_overall is not None else None,
               "judge_model": JUDGE_MODEL if use_judge else None, "gate": GATE, "gate_passed": gate_pass, "seconds": round(seconds, 1),
               "run_at": time.strftime("%Y-%m-%d %H:%M")}
    write_reports(summary, results)
    print(json.dumps({k: v for k, v in summary.items() if k != "gate"}, indent=2))
    return gate_pass


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--suite", default="all", choices=["all", "regression"]); p.add_argument("--no-judge", action="store_true")
    p.add_argument("--shard"); p.add_argument("--merge", action="store_true")
    a = p.parse_args(); use_judge = not a.no_judge
    if a.merge:
        parts = sorted(SHARDS.glob("shard_*.json"))
        results = [r for f in parts for r in json.loads(f.read_text())]
        order = {c["id"]: i for i, c in enumerate(load_cases("all"))}
        results.sort(key=lambda r: order[r["case"]["id"]])
        for r in results:  # re-apply the current deterministic checks to the stored trajectories
            r["trajectory"]["agents"] = list(dict.fromkeys(r["trajectory"]["agents"]))
            r["checks"] = run_checks(r["case"], r["trajectory"]); r["checks_passed"] = all(x["passed"] for x in r["checks"])
        return finalize(results, "all", results[0]["judge"] is not None, sum(r["trajectory"]["seconds"] for r in results))
    cases = load_cases(a.suite)
    if a.shard:
        k, n = map(int, a.shard.split("/")); cases = cases[k - 1::n]
    t0 = time.time()
    results = asyncio.run(evaluate(cases, use_judge))
    if a.shard:
        SHARDS.mkdir(parents=True, exist_ok=True)
        (SHARDS / f"shard_{k}of{n}.json").write_text(json.dumps(results, default=str))
        print(f"saved shard {a.shard}; run `python -m evals.run --merge` when all shards are done")
        return True
    return finalize(results, a.suite, use_judge, time.time() - t0)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
