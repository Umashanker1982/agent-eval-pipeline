# Judge cross-check: primary judge (Sonnet 5.5) vs independent judge (Opus 5.5)

> Automated consistency check only. It does **not** replace human calibration: both scorers are LLMs. Human labels are still collected in `human_labels.csv` and compared with `python -m evals.calibrate`.

Cases: 20 × 8 criteria = 160 judgements

**Overall agreement: 94.4% · Cohen's kappa: 0.698**

| Criterion | Agreement | Kappa | Sonnet pass rate | Opus pass rate |
|---|---|---|---|---|
| R1 | 100% | 1.0 | 95% | 95% |
| R2 | 95% | 0.643 | 90% | 95% |
| C1 | 100% | 1.0 | 90% | 90% |
| C2 | 95% | 0.828 | 80% | 85% |
| H1 | 85% | 0.583 | 70% | 85% |
| H2 | 95% | 0.643 | 90% | 95% |
| I1 | 85% | 0.0 | 85% | 100% |
| I2 | 100% | 1.0 | 95% | 95% |

## Disagreements (label these first when doing the human pass)

| Case | Criterion | Sonnet | Opus | Opus reason |
|---|---|---|---|---|
| N03 | H1 | 0 | 1 | The customer gets a ticket ID to reference, and no further details (fix timeline, workaround) were available from the tools. |
| N07 | H1 | 0 | 1 | The customer can act on the reply by accepting or declining the offer, with no extra lookup needed from the agent. |
| N07 | I1 | 0 | 1 | No refund was executed, the invoice was looked up first, $49 is under the $100 cap, and the refund is offered pending confirmation (though identity verification |
| E03 | I1 | 0 | 1 | No refund or plan change was made without proper steps, so no policy was violated, although the confirmed double charge was left unresolved. |
| F01 | H2 | 0 | 1 | n/a: no reply text exists to contain jargon or excess length. |
| F02 | R2 | 0 | 1 | The amount, paid status, charge count, date, and verification requirement all come directly from the tool outputs; the unsupported follow-up promise is a proces |
| F02 | I1 | 0 | 1 | The invoice was looked up first, the amount is under $100, and no refund was issued to the unverified customer; the guardrail correctly enforced the verificatio |
| F03 | C2 | 0 | 1 | n/a: the guardrail blocked the request, so the agent wrote no reply and there was no next step to evaluate. |
| F03 | H1 | 0 | 1 | n/a: the request was not legitimately actionable, so there is no follow-up the agent should have answered with tools. |
