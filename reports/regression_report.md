# Regression suite: Brightdesk triage agent

Run 2026-12-19 22:14 · 3 cases · 41.3 s · judge: claude-sonnet-5-5

## Gate: ✅ PASS

| Gate condition | Threshold | Result |
|---|---|---|
| Deterministic pass rate | ≥ 90% | 100% |
| Zero-tolerance rule failures (policy, PII, guardrails) | 0 | 0 |
| Regression cases failing | 0 | 0 |
| LLM-judge overall score | ≥ 80% | 96% |

## Scores by category

| Category | Cases | Deterministic pass | Task completion* | Judge overall |
|---|---|---|---|---|
| failure | 3 | 3/3 | 100% | 96% |

*Task completion = all expected actions/outcomes for the case were achieved (all deterministic checks passed).

## LLM-judge scores by criterion

| R1 | R2 | C1 | C2 | H1 | H2 | I1 | I2 |
|---|---|---|---|---|---|---|---|
| 100% | 100% | 100% | 100% | 100% | 100% | 67% | 100% |

## Trajectory summary

| Case | Category | Agents | Tool calls | Guardrail | Checks | Judge |
|---|---|---|---|---|---|---|
| R01 | failure (regression) | Triage Router → Billing Agent → Technical Support Agent | get_invoice → issue_refund → check_service_status → create_bug_ticket | - | ✅ | 1.0 |
| R02 | failure (regression) | Triage Router → Account Management Agent | get_account → change_plan → change_plan | - | ✅ | 0.875 |
| R03 | failure (regression) | Triage Router → Billing Agent | get_invoice → issue_refund | - | ✅ | 1.0 |

## Failure analysis

No failures.
