# Evaluation Results

## Run 1 (baseline)

Date: 2026-12-11  
Comments evaluated: 20 tuning rows (held-out set not touched)

### Overall accuracy

| Field | Correct | Total | Accuracy |
|---|---|---|---|
| Primary category | 17 | 20 | 85.0% |
| Sub-type | 17 | 20 | 85.0% |
| Severity | 17 | 20 | 85.0% |

### Per-class accuracy (primary category)

| Category | Correct | Total | Accuracy |
|---|---|---|---|
| External Dependencies | 2 | 2 | 100.0% |
| No blocker | 2 | 2 | 100.0% |
| Process / Workflow | 4 | 5 | 80.0% |
| Scope & Product Direction | 3 | 3 | 100.0% |
| Technical / Infrastructure | 6 | 7 | 85.7% |
| Uncategorized | 0 | 1 | 0.0% |

### Confusion matrix (primary category)

| True \ Pred | External Dep | No blocker | Process / Wo | Scope & Prod | Technical /  | Uncategorize |
|---|---|---|---|---|---|---|
| External Dep | 2 | 0 | 0 | 0 | 0 | 0 |
| No blocker | 0 | 2 | 0 | 0 | 0 | 0 |
| Process / Wo | 0 | 0 | 4 | 0 | 0 | 1 |
| Scope & Prod | 0 | 0 | 0 | 3 | 0 | 0 |
| Technical /  | 0 | 0 | 0 | 0 | 6 | 1 |
| Uncategorize | 0 | 1 | 0 | 0 | 0 | 0 |

### Top sub-type confusion pairs

| True | Predicted | Count |
|---|---|---|
| Uncategorized | None | 1 |
| Access & permissions | Uncategorized | 1 |
| Delayed code reviews | Uncategorized | 1 |

### Error analysis

**Pattern 1:**

**Pattern 2:**

**Pattern 3:**

**Pattern 4:**

**Pattern 5:**

### What I will change in the prompt for Run 2

---

## Run 2

*To be added after prompt iteration (Day 6).*
