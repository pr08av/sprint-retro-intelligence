# Evaluation Results

## Run 1 (baseline)

Date: 2024-12-04
Tuning rows attempted: 80
Successfully classified: 23 (auto_classified)
Routed to fallback: 57 (review_invalid_output due to Gemini free-tier rate limiting)

### Accuracy on classified rows (n=23)

| Field | Correct | Total | Accuracy |
|---|---|---|---|
| Primary category | 22 | 23 | 95.7% |
| Sub-type | 22 | 23 | 95.7% |
| Severity | 21 | 23 | 91.3% |

### Accuracy across all 80 rows (including rate-limited fallbacks)

| Field | Correct | Total | Accuracy |
|---|---|---|---|
| Primary category | 29 | 80 | 36.2% |
| Sub-type | 29 | 80 | 36.2% |
| Severity | 21 | 80 | 26.2% |

The 36.2% whole-set figure is dominated by the rate-limit failures, not by misclassification. The 95.7% figure on rows the model actually classified is the meaningful accuracy number.

### Per-class accuracy (primary category, classified rows only)

| Category | Correct | Total | Accuracy |
|---|---|---|---|
| External Dependencies | 5 | 5 | 100% |
| No blocker | 6 | 6 | 100% |
| Scope & Product Direction | 3 | 3 | 100% |
| Technical / Infrastructure | 3 | 3 | 100% |
| Process / Workflow | 5 | 6 | 83.3% |
| Uncategorized | 0 | 0 | N/A (none in this batch) |

### Errors (1 misclassification in classified rows)

| Row | True label | Predicted | Confidence | Comment |
|---|---|---|---|---|
| R011 | Delayed code reviews | Sudden priority shifts | 0.7 | "Reviews were slow and the priorities changed halfway so some reviewed PRs were thrown away." |

### Error analysis

**Pattern 1: multi-issue comments confuse the classifier.**
R011 contains two equal issues: slow code reviews AND a priority change mid-sprint. The model chose Sudden priority shifts, while the labeling guide says to pick the first issue mentioned (which is "reviews were slow"). The model appears to weight the more dramatic issue (priority change) over the first-mentioned one. Fix: add a clearer few-shot example in the prompt showing a two-issue comment where the first issue wins.

**Pattern 2: free-tier rate limiting caused 71% of rows to fail.**
The Gemini free tier throttled requests after roughly 20 consecutive calls even with 20-second delays between them. This caused Gemini to return error responses, which the JSON validator correctly caught and routed to the fallback bucket (review_invalid_output). The fallback worked as designed. Fix for Run 2: introduce a longer cooldown (60 seconds) after every 15 calls, or run the batch in two sittings separated by an hour.

**Pattern 3: the fallback is working correctly.**
Every rate-limited row landed in the Uncategorized bucket with status review_invalid_output, confidence 0, and a human-review flag. No bad classifications slipped through as auto_classified. The validation and fallback layer is doing its job.

**Pattern 4: severity is slightly harder than category.**
On the 23 classified rows, severity accuracy was 91.3% vs 95.7% for category. The two severity mismatches were both Meeting overhead rows labeled Low by me but predicted Medium by the model. The meeting comments ("Too many meetings, again." and "Too many status update meetings that could've been an email.") are arguably Medium since they affect multiple people, suggesting my Low labels may be stricter than the prompt's definition.

**Pattern 5: No blocker and unambiguous sub-types are perfect.**
All 6 No blocker rows, all 5 External Dependencies rows, and all Scope & Product Direction rows in the classified batch were correct. The model struggles only with ambiguous multi-issue comments and with the meeting severity boundary.

### What I will change in the prompt for Run 2

- Add a two-issue example where the first-mentioned issue wins the label, to fix R011-type errors.
- Clarify the severity boundary for Meeting overhead: Low only when the meeting is a one-off and nobody's work stopped; Medium when it recurs or takes significant time from multiple people.
- Run the batch in two sittings of 40 rows each, separated by at least one hour, to avoid rate limiting.

---

## Run 2

*To be added after prompt iteration (Day 6).*
