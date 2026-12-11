# Evaluation Results

Classifier: Gemini (free tier) via n8n, with a strict system prompt, JSON validation, one retry and a human-review fallback.
Data: synthetic retro comments, hand-labeled by me (see `docs/labeling-guide.md`). 80 tuning rows and 20 held-out rows.

## Summary

| Run | Model | Prompt | Rows classified | Category | Sub-type | Severity |
|---|---|---|---|---|---|---|
| Run 1 (baseline) | Gemini 3 Flash | v1 | 23 of 80 (57 rate-limited) | 95.7% (22/23) | 95.7% (22/23) | 91.3% (21/23) |
| Run 2 | Gemini 3.1 Flash Lite | v2 (+ two-issue example) | 80 of 80 | 97.5% (78/80) | 97.5% (78/80) | 88.8% (71/80) |
| Run 3 (final prompt, tuning set) | Gemini 3.1 Flash Lite | v3 (+ meeting severity rule, decision rules 10 and 11) | 80 of 80 | 98.8% (79/80) | 98.8% (79/80) | 95.0% (76/80) |
| **Holdout (20 unseen rows)** | Gemini 3.1 Flash Lite | v3 (unchanged) | 20 of 20 | **85.0% (17/20)** | **85.0% (17/20)** | **85.0% (17/20)** |

**Headline number: 85% on held-out comments** (n=20). With only 20 rows, the 95% confidence interval is roughly 64% to 95%, so treat it as an estimate, not a precise figure.

**How to read the gap:** the tuning set scores (up to 98.8%) are optimistic, because I wrote prompt rules while looking at those same comments. The holdout rows were never used for tuning, so 85% is the honest figure.

### Caveats

- **Run 1 vs Run 2 is not a clean prompt comparison.** The model changed (Gemini 3 Flash to 3.1 Flash Lite) because the free tier allows only 20 requests per day on Gemini 3 Flash, which caused 57 of 80 rows in Run 1 to hit the fallback. Compared on the 23 rows Run 1 classified, accuracy was 95.7%.
- **Run 1 all-80 figure:** 36.2% category, 36.2% sub-type, 26.2% severity. This reflects rate-limit failures, not misclassification.
- **Measurement tool fixed between runs.** An earlier Run 3 attempt was discarded because the batch script matched results by row position. Two late-arriving rows may have shifted later results, so the script now matches by comment text.
- **Holdout run interrupted once.** The first attempt stopped early because Gemini was slow (late rows arrived 2 to 5 minutes after the script stopped waiting). The rest was run with the same prompt and workflow. Two rows that had hit an API failure on the first try (R005, R017) were retried once. R066 hit the fallback on its only attempt and was not retried, so it counts as an error.

## Run 1 (baseline)

Tuning rows attempted: 80. Classified: 23. Fallback (`review_invalid_output`): 57.

The one misclassification: R011 ("Reviews were slow and the priorities changed halfway...") was labeled Sudden priority shifts instead of Delayed code reviews. It contains two equal issues; my guide says to label the first one mentioned.

Fallback behaviour: every rate-limited row landed in Uncategorized with confidence 0 and a human-review status. No bad classification slipped through as `auto_classified`.

## Run 2

All 80 rows classified. Errors: R011 (two-issue comment, fixed in Run 3), R064 and R095 (see below), and 9 severity errors, of which 5 were Meeting overhead rows I labeled Low and the model called Medium.

## Run 3 (final prompt, tuning set)

| Category | Correct | Total | Accuracy |
|---|---|---|---|
| External Dependencies | 10 | 10 | 100% |
| No blocker | 12 | 12 | 100% |
| Process / Workflow | 23 | 23 | 100% |
| Scope & Product Direction | 10 | 10 | 100% |
| Technical / Infrastructure | 18 | 18 | 100% |
| Uncategorized | 6 | 7 | 85.7% |

Remaining error: R090 ("Time logging again... Annoying but not blocking anything") was labeled No blocker by the model. My new decision rule 11 ("if the comment says it is not a blocker, use No blocker") fixed R064 but broke R090. Severity errors: R032, R071, R090, R092.

## Holdout (20 unseen rows, run once with the final prompt)

| Category | Correct | Total | Accuracy |
|---|---|---|---|
| External Dependencies | 2 | 2 | 100% |
| No blocker | 2 | 2 | 100% |
| Process / Workflow | 4 | 5 | 80.0% |
| Scope & Product Direction | 3 | 3 | 100% |
| Technical / Infrastructure | 6 | 7 | 85.7% |
| Uncategorized | 0 | 1 | 0% |

Confusion matrix (rows = true label, columns = predicted):

| True \ Pred | External | No blocker | Process | Scope | Technical | Uncategorized |
|---|---|---|---|---|---|---|
| External Dependencies | 2 | 0 | 0 | 0 | 0 | 0 |
| No blocker | 0 | 2 | 0 | 0 | 0 | 0 |
| Process / Workflow | 0 | 0 | 4 | 0 | 0 | 1 |
| Scope & Product Direction | 0 | 0 | 0 | 3 | 0 | 0 |
| Technical / Infrastructure | 0 | 0 | 0 | 0 | 6 | 1 |
| Uncategorized | 0 | 1 | 0 | 0 | 0 | 0 |

## Error analysis

**Pattern 1: prompt patches aimed at one tuning row caused errors on unseen data.**
Rule 10 ("if reviews were skipped or never happened, use Uncategorized") was added to fix R095 (test scripts with no review at all). On the holdout it likely caused R096 ("Only two people can review the payments module and both were on leave. Blocked.") to be labeled Uncategorized instead of Delayed code reviews. Rule 11 had the same pattern: it fixed R064 and broke R090 in the tuning set. Lesson: rules written to fix one example can over-trigger on similar-looking comments. Any further rule needs a fresh evaluation set.

**Pattern 2: items that are neither blockers nor taxonomy issues are ambiguous.**
R007 ("Feature idea: let us tag retro comments by theme") was labeled No blocker by the model, while my guide puts feature ideas under Uncategorized. The prompt's Uncategorized definition did not mention feature ideas. The error repeats the boundary between "not a blocker" and "real issue outside the taxonomy", also seen in R064 and R090. Fix for the next iteration: list feature ideas explicitly under Uncategorized.

**Pattern 3: the fallback caught a failure instead of hiding it.**
R066 ("Test data folder got locked down again. Can't validate anything...") returned `review_invalid_output` with confidence 0, so the pipeline routed it to human review instead of guessing. It counts as an error in the score, but it is the intended behavior for an unparseable response. Worth investigating whether this comment reliably produces invalid output.

**Pattern 4: severity depends on judgment calls the prompt cannot fully capture.**
R088 (a requirement buried in a ticket comment) was labeled Low by me because no impact was stated, while the model said Medium. Across runs, the persistent severity disagreements (R032, R071, R092) are cases where my own labels were arguably strict or lenient. Always predicting Medium would score about 74% on severity in my data, so severity accuracy needs per-class reporting, not just the overall figure.

**Pattern 5: reliability on the free tier is a real constraint.**
Run 1 lost 57 of 80 rows to rate limits, and the holdout run saw 2 to 5 minute response delays. The validation, retry and fallback layers kept every failure visible (`review_invalid_output`), and none was silently misclassified.

## What I would do next

- Add feature ideas to the Uncategorized definition and narrow rule 10 to cases where the comment says no review took place.
- Build a larger fresh evaluation set (50 or more rows), since 20 rows gives wide uncertainty.
- Report severity per class, not only overall.
- Use a paid or higher-quota tier for evaluation, or evaluate in batches spread across days.
