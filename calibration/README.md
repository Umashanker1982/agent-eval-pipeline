# Calibration: how to label

1. Open [labeling_sheet.md](labeling_sheet.md). It has 20 transcripts. **The judge's scores are hidden on purpose.**
2. For each case, fill one row in [human_labels.csv](human_labels.csv). Mark each of the 8 rubric criteria in [../evals/rubric.md](../evals/rubric.md) as `1` (met) or `0` (not met). Put your name in `labeler`, and add a short note where you hesitated.
3. Run `python -m evals.calibrate`. It writes `calibration_report.md` with:
   - overall agreement;
   - Cohen's kappa, overall and per criterion;
   - every case where the judge and the human disagree.
4. Add a short "rubric changes" note at the end of the report, based on the disagreements. For example: make H1 say whether an escalation without a case ID counts as actionable.
