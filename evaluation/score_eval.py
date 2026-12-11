"""
score_eval.py  –  fixed version
"""
import csv, collections, pathlib, datetime, sys

INPUT_CSV = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("evaluation/run1_outputs.csv")
OUT_MD    = pathlib.Path("evaluation/latest_scores.md")

def pct(n, d): return f"{100*n/d:.1f}%" if d else "N/A"

def clean(s): return str(s).strip()

def main():
    rows = list(csv.DictReader(open(INPUT_CSV, encoding="utf-8")))
    latest = {}
    for r in rows:            # if a row was re-run, keep its newest result
        latest[r["row_id"]] = r
    rows = list(latest.values())
    total = len(rows)
    print(f"\n{total} rows loaded")

    # status breakdown
    status_counts = collections.Counter(clean(r.get("pred_status","")) for r in rows)
    print("\nStatus breakdown:")
    for s,n in status_counts.most_common(): print(f"  {s}: {n}")

    # accuracy — count correct regardless of status
    fields = [
        ("primary_category", "true_primary",  "pred_primary"),
        ("sub_issue_tag",    "true_sub",       "pred_sub"),
        ("severity",         "true_severity",  "pred_severity"),
    ]
    print("\nAccuracy (all rows):")
    scores = {}
    for label, tc, pc in fields:
        correct = sum(1 for r in rows if clean(r[tc]) == clean(r[pc]) and clean(r[pc]) != "")
        predicted = sum(1 for r in rows if clean(r[pc]) != "")
        scores[label] = (correct, total, predicted)
        print(f"  {label:25s}: {correct}/{total} ({pct(correct,total)})  "
              f"[{predicted} had a prediction, {total-predicted} empty]")

    # per-class
    by_class = collections.defaultdict(lambda:[0,0])
    for r in rows:
        t = clean(r["true_primary"]); p = clean(r["pred_primary"])
        by_class[t][1] += 1
        if t == p and p: by_class[t][0] += 1
    print("\nPer-class accuracy (primary_category):")
    for cls in sorted(by_class):
        c,n = by_class[cls]; print(f"  {cls:35s}: {c}/{n} ({pct(c,n)})")

    # confusion matrix
    all_cats = sorted({clean(r["true_primary"]) for r in rows} |
                      {clean(r["pred_primary"]) for r in rows if clean(r["pred_primary"])})
    conf = collections.Counter((clean(r["true_primary"]), clean(r["pred_primary"])) for r in rows)
    short = {c: c[:12] for c in all_cats}
    print("\nConfusion matrix (rows=true, cols=predicted):")
    print("  True\\Pred         " + "  ".join(f"{short[c]:12s}" for c in all_cats))
    for t in all_cats:
        print(f"  {short[t]:17s}" + "  ".join(f"{conf[(t,p)]:12d}" for p in all_cats))

    # errors
    errors = [r for r in rows if
              clean(r["true_primary"]) != clean(r["pred_primary"]) or
              clean(r["true_sub"])     != clean(r["pred_sub"])]
    print(f"\n{len(errors)} rows with a category or sub-type error")
    pair_counts = collections.Counter(
        (clean(r["true_sub"]), clean(r["pred_sub"])) for r in errors
        if clean(r["true_sub"]) != clean(r["pred_sub"]) and clean(r["pred_sub"])
    )
    print("\nTop 10 sub-type confusion pairs (true → predicted):")
    for (t,p),n in pair_counts.most_common(10):
        print(f"  {t:35s} → {p:35s} ({n}x)")

    print("\nAll misclassified rows:")
    for r in errors:
        print(f"  {r['row_id']}  true={clean(r['true_sub']):30s}  "
              f"pred={clean(r['pred_sub']):30s}  conf={r['pred_confidence']}  "
              f"status={r['pred_status']}  | {r['comment_text'][:60]}")

    sev_errors = [r for r in rows if clean(r["true_severity"]) != clean(r["pred_severity"])]
    print(f"\n{len(sev_errors)} rows with a severity error (true -> predicted):")
    for r in sev_errors:
        print(f"  {r['row_id']}  {clean(r['true_sub']):28s} true={clean(r['true_severity']):6s} pred={clean(r['pred_severity']):6s} | {r['comment_text'][:70]}")

    # write latest_scores.md (results.md is never overwritten)
    OUT_MD.parent.mkdir(exist_ok=True)
    pc,pt,pp = scores["primary_category"]
    sc,st,sp = scores["sub_issue_tag"]
    vc,vt,vp = scores["severity"]
    md = f"""# Evaluation Results

## Run 1 (baseline)

Date: {datetime.date.today().isoformat()}  
Comments evaluated: {total} tuning rows (held-out set not touched)

### Overall accuracy

| Field | Correct | Total | Accuracy |
|---|---|---|---|
| Primary category | {pc} | {pt} | {pct(pc,pt)} |
| Sub-type | {sc} | {st} | {pct(sc,st)} |
| Severity | {vc} | {vt} | {pct(vc,vt)} |

### Per-class accuracy (primary category)

| Category | Correct | Total | Accuracy |
|---|---|---|---|
"""
    for cls in sorted(by_class):
        c,n = by_class[cls]; md += f"| {cls} | {c} | {n} | {pct(c,n)} |\n"

    md += f"""
### Confusion matrix (primary category)

| True \\ Pred | {" | ".join(short[c] for c in all_cats)} |
|---|{"---|"*len(all_cats)}
"""
    for t in all_cats:
        md += f"| {short[t]} | {' | '.join(str(conf[(t,p)]) for p in all_cats)} |\n"

    md += """
### Top sub-type confusion pairs

| True | Predicted | Count |
|---|---|---|
"""
    for (t,p),n in pair_counts.most_common(10):
        md += f"| {t} | {p} | {n} |\n"

    md += """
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
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(f"\nDraft results.md saved to {OUT_MD}")

if __name__ == "__main__":
    main()
