"""
run_eval.py  -  matches results by comment text (not by row position)

  python evaluation/run_eval.py --batch 1      (tune rows, 3 batches)
  python evaluation/run_eval.py --batch 2
  python evaluation/run_eval.py --batch 3
  python evaluation/run_eval.py --split holdout  (all 20 holdout rows)

Reads the Google Sheet ID from sheet_id.txt in the repo root.
"""
import csv, json, time, urllib.request, pathlib, sys, argparse

WEBHOOK_URL   = "http://localhost:5678/webhook/retro"
LABELED_CSV   = pathlib.Path("data/labeled-eval-set.csv")
OUTPUT_CSV    = pathlib.Path("evaluation/run1_outputs.csv")
CREDS_FILE    = pathlib.Path("credentials.json")
SHEET_ID      = pathlib.Path("sheet_id.txt").read_text().strip() if pathlib.Path("sheet_id.txt").exists() else "YOUR_SHEET_ID"
SHEET_NAME    = "retro-tracker"
DELAY_SECONDS = 10
POLL_WAIT     = 4
POLL_MAX      = 45     # up to ~3 minutes of waiting per row

parser = argparse.ArgumentParser()
parser.add_argument("--batch", type=int, choices=[1,2,3], default=1)
parser.add_argument("--split", choices=["tune","holdout"], default="tune")
parser.add_argument("--resume", action="store_true",
                    help="skip rows already auto_classified in the output CSV; re-run the rest")
args = parser.parse_args()
if args.split == "holdout":
    OUTPUT_CSV = pathlib.Path("evaluation/holdout_outputs.csv")

import gspread
from google.oauth2.service_account import Credentials
creds = Credentials.from_service_account_file(
    str(CREDS_FILE), scopes=["https://www.googleapis.com/auth/spreadsheets"])
ws = gspread.authorize(creds).open_by_key(SHEET_ID).worksheet(SHEET_NAME)
print("Connected to Google Sheet.")

def fire(row):
    payload = json.dumps({
        "sprint_id": row["sprint_id"], "team_name": row["team_name"],
        "submitted_by": row.get("submitted_by", "unknown"),
        "comment_text": row["comment_text"],
    }).encode()
    req = urllib.request.Request(WEBHOOK_URL, data=payload,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120): pass
    except Exception:
        pass

def find_row(base, comment):
    """Find the newest sheet row (added after this run began) with this exact comment."""
    try:
        recs = ws.get_all_records()
    except Exception:
        return {}
    hits = [r for r in recs[base:] if str(r.get("raw_comment", "")).strip() == comment.strip()]
    return hits[-1] if hits else {}

def poll(base, comment):
    for _ in range(POLL_MAX):
        time.sleep(POLL_WAIT)
        r = find_row(base, comment)
        if r:
            return r
    return {}

def to_pred(sr):
    if not sr:
        return {}
    return {"pred_primary": sr.get("primary_category", ""), "pred_sub": sr.get("sub_issue_tag", ""),
            "pred_severity": sr.get("severity", ""), "pred_confidence": sr.get("confidence", ""),
            "pred_insight": sr.get("actionable_insight", ""), "pred_status": sr.get("status", "")}

FIELDS = ["row_id","sprint_id","team_name","submitted_by","comment_text","split",
          "true_primary","true_sub","true_severity",
          "pred_primary","pred_sub","pred_severity","pred_confidence","pred_insight","pred_status"]

def write_results(results):
    exists = OUTPUT_CSV.exists()
    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as out:
        w = csv.DictWriter(out, fieldnames=FIELDS, extrasaction="ignore")
        if not exists:
            w.writeheader()
        for row, pred in results:
            w.writerow({
                "row_id": row["row_id"], "sprint_id": row["sprint_id"], "team_name": row["team_name"],
                "submitted_by": row.get("submitted_by", "unknown"), "comment_text": row["comment_text"],
                "split": row["split"], "true_primary": row.get("primary_category", ""),
                "true_sub": row.get("sub_issue_tag", ""), "true_severity": row.get("severity", ""),
                **pred})

def main():
    OUTPUT_CSV.parent.mkdir(exist_ok=True)
    all_rows = [r for r in csv.DictReader(open(LABELED_CSV, encoding="utf-8"))
                if r.get("split", "").strip().lower() == args.split]
    size = len(all_rows) // 3
    batches = {1: all_rows[:size], 2: all_rows[size:size*2], 3: all_rows[size*2:]}
    rows = all_rows if args.split == "holdout" else batches[args.batch]
    if args.resume and OUTPUT_CSV.exists():
        done = {r["row_id"] for r in csv.DictReader(open(OUTPUT_CSV, encoding="utf-8"))
                if r.get("pred_status") == "auto_classified"}
        rows = [r for r in rows if r["row_id"] not in done]
        print(f"Resuming: {len(done)} rows already classified are kept, {len(rows)} rows will be (re)run.")
    print(f"\nRunning {len(rows)} rows ({args.split}" + ("" if args.split == "holdout" else f", batch {args.batch}/3") + ")\n")

    base = len(ws.get_all_records())      # only look at rows added after this point
    results, fails, notfound = [], 0, 0

    for i, row in enumerate(rows, 1):
        print(f"[{i:02d}/{len(rows)}] {row['row_id']} - {row['comment_text'][:60]}...")
        fire(row)
        time.sleep(DELAY_SECONDS)
        pred = to_pred(poll(base, row["comment_text"]))
        results.append((row, pred))
        ok = lambda a, b: "OK " if pred.get(a, "") == row.get(b, "") else "ERR"
        print(f"       category {ok('pred_primary','primary_category')}  sub-type {ok('pred_sub','sub_issue_tag')}  "
              f"severity {ok('pred_severity','severity')}  conf={pred.get('pred_confidence','')}  status={pred.get('pred_status','') or 'NOT FOUND YET'}")
        st = pred.get("pred_status", "")
        fails = fails + 1 if st == "review_invalid_output" else 0
        notfound = notfound + 1 if st == "" else 0
        if fails >= 3 or notfound >= 5:
            write_results(results)
            print("\nSTOPPING: 3 rows in a row failed. Gemini is probably out of quota or n8n is down.")
            print("Partial results were saved. Delete the output CSV before starting again.")
            sys.exit(1)

    # sweep: keep checking (up to 5 minutes) for rows that landed in the sheet late
    missing = [k for k, (r, p) in enumerate(results) if not p]
    if missing:
        print(f"\nWaiting up to 5 minutes for {len(missing)} late row(s)...")
        deadline = time.time() + 300
        while missing and time.time() < deadline:
            time.sleep(15)
            for k in list(missing):
                p = to_pred(find_row(base, results[k][0]["comment_text"]))
                if p:
                    results[k] = (results[k][0], p)
                    missing.remove(k)
                    print(f"  {results[k][0]['row_id']}: found")
        for k in missing:
            print(f"  {results[k][0]['row_id']}: still missing")

    write_results(results)
    print(f"\nDone. Results saved to {OUTPUT_CSV}")
    if args.split == "holdout":
        print("Next: python evaluation/score_eval.py evaluation/holdout_outputs.csv")
    elif args.batch < 3:
        print(f"Next: python evaluation/run_eval.py --batch {args.batch + 1}")
    else:
        print("Next: copy evaluation\\run1_outputs.csv evaluation\\run3_outputs.csv, then score it.")

main()
