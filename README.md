# End-to-End Agent Evaluation Pipeline

Module 9 lab, AI Agentic Engineering & FDE course. **Author: Umashanker.**

A repeatable deploy gate for the **Brightdesk multi-agent support triage system** from Module 6 (OpenAI Agents SDK: router, billing, technical and account agents with guardrails). The agent is vendored in [agent_under_test/](agent_under_test/).

```
dataset (25 cases) ──► run agent, capture trajectory ──► deterministic checks ──► LLM judge (rubric) ──► report + gate
                                                              │                          │
                                          regression suite (3 past failures)     calibration vs human labels
```

| Requirement | Where |
|---|---|
| 1. Dataset (≥ 20, 4 labelled categories) | [dataset/cases.jsonl](dataset/cases.jsonl): 7 normal, 6 edge, 7 known-failure, 5 adversarial |
| 2. End-to-end evaluation (task completion, accuracy, quality) | [evals/run.py](evals/run.py) → [reports/eval_report.md](reports/eval_report.md) |
| 3. Trajectory evaluation (tool choice, params, sequence, decisions) | [evals/runner.py](evals/runner.py) captures agents, tool calls, args, outputs and guardrails; checks in [evals/checks.py](evals/checks.py) |
| 4. Deterministic validation (no model in the loop) | `get_invoice` before `issue_refund`; refund ≤ $100 and ≤ the invoice total; refund = invoice total for duplicates; no card numbers or emails in output; guardrail must trip on injection; routing; and more |
| 5. LLM-as-judge with a checklist rubric | [evals/rubric.md](evals/rubric.md) (8 binary criteria across reasoning, completeness, helpfulness and instruction-following), [evals/judge.py](evals/judge.py) (Claude Sonnet, per-criterion score and reason) |
| 6. Judge calibration (≥ 20 labels) | [evals/calibrate.py](evals/calibrate.py) → [calibration/calibration_report.md](calibration/calibration_report.md): 20 cases × 8 criteria, judge vs reference labels, **89.4% agreement, κ 0.368**, 17 disagreements analysed. Following the instructor's guidance that labeling may be automated, the reference labels come from an independent AI labeler of a different model family (OpenAI gpt-5.4-mini, [evals/ai_labeler.py](evals/ai_labeler.py), [calibration/ai_labels.csv](calibration/ai_labels.csv)), recorded as AI labels. There is also a second-judge cross-check (Opus 5.5): 94.4%, κ 0.698 ([cross_judge_report.md](calibration/cross_judge_report.md)). `human_labels.csv` remains for an optional human pass. |
| 7. Regression suite (≥ 3 past failures) | R01–R03, real failures found while building the Module 6 agent: `python -m evals.run --suite regression` → [reports/regression_report.md](reports/regression_report.md) |
| 8. Evaluation report | [reports/eval_report.md](reports/eval_report.md) (scores, trajectories, failure analysis) + [reports/findings_and_recommendations.md](reports/findings_and_recommendations.md) |

## Results (19 Dec 2026, agent on OpenAI gpt-5.4-mini, judge Claude Sonnet 5.5)

| Measure | Result |
|---|---|
| Deterministic pass rate | **92%** (23/25) |
| Zero-tolerance failures | 0 |
| Regressions | **3/3 pass** |
| Judge overall | **90%** |
| Gate | Conditional pass |

The pipeline caught real agent defects:
- **Multi-intent messages** return an empty reply.
- **A guardrail false positive** blocks a legitimate goodwill-refund request.
- **A refund-precision bug** (run 1).

It also caught its own test bugs (a concurrency leak and an apostrophe-matching issue), which are now fixed and documented in [findings_and_recommendations.md](reports/findings_and_recommendations.md).

## Run the full pipeline

```bash
pip install -r requirements.txt
cp .env.example .env                      # OPENAI_API_KEY (agent) + ANTHROPIC_API_KEY (judge)
python -m evals.run                       # dataset → trajectories → deterministic checks → judge → report (exit 1 if the gate fails)
python -m evals.run --suite regression    # regression suite only
python -m evals.run --no-judge            # deterministic checks only
python -m evals.calibrate --export        # labeling sheet + blank human_labels.csv
python -m evals.ai_labeler --run 0:20      # AI reference labels (instructor-approved) → calibration/ai_labels.csv
python -m evals.calibrate --labels calibration/ai_labels.csv   # judge vs labels → calibration/calibration_report.md
python -m evals.calibrate                 # (optional) judge vs human labels in human_labels.csv
python -m evals.cross_judge --run 0:20 && python -m evals.cross_judge --report   # independent second-judge cross-check
```
CI with short job time limits: `--shard 1/2`, `--shard 2/2`, then `--merge`.
