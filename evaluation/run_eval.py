"""
run_eval.py  –  revised approach
Sends the 80 tuning comments to n8n (fire-and-forget),
waits for each row to appear in the Google Sheet, then records the result.

Before running:
  pip install gspread google-auth --break-system-packages

Setup (one time):
  1. Google Cloud Console > APIs & Services > Credentials
     > Create Credentials > Service Account. Name: eval-reader. Click Done.
  2. Click the new account > Keys > Add Key > JSON. Save the file.
  3. Rename it credentials.json and put it in your repo root.
  4. Open Retro Tracker sheet > Share with the service account email
     (eval-reader@YOUR-PROJECT.iam.gserviceaccount.com). Give Editor access.
  5. Set SHEET_ID below to your real Sheet ID.
"""

import csv, json, time, urllib.request, pathlib

WEBHOOK_URL   = "http://localhost:5678/webhook/retro"
LABELED_CSV   = pathlib.Path("data/labeled-eval-set.csv")
OUTPUT_CSV    = pathlib.Path("evaluation/run1_outputs.csv")
CREDS_FILE    = pathlib.Path("credentials.json")
SHEET_ID      = "1vwn6HXzhuMzX6ZBxLqgjgNrU0rSUEkhtiaHSQv3bPck"   # <- paste your real Sheet ID here
SHEET_NAME    = "retro-tracker"
DELAY_SECONDS = 20
POLL_WAIT     = 3
POLL_MAX      = 20

try:
    import gspread
    from google.oauth2.service_account import Credentials
    creds = Credentials.from_service_account_file(
        str(CREDS_FILE),
        scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    gc = gspread.authorize(creds)
    ws = gc.open_by_key(SHEET_ID).worksheet(SHEET_NAME)
    USE_SHEET = True
    print("Connected to Google Sheet.")
except Exception as e:
    print(f"Sheet connection failed: {e}")
    USE_SHEET = False

def fire(row):
    payload = json.dumps({
        "sprint_id":    row["sprint_id"],
        "team_name":    row["team_name"],
        "submitted_by": row.get("submitted_by","unknown"),
        "comment_text": row["comment_text"],
    }).encode()
    req = urllib.request.Request(
        WEBHOOK_URL, data=payload,
        headers={"Content-Type":"application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=120): pass
    except Exception: pass

def poll(before):
    for _ in range(POLL_MAX):
        time.sleep(POLL_WAIT)
        try:
            all_rows = ws.get_all_records()
            if len(all_rows) > before:
                return all_rows[-1], len(all_rows)
        except Exception: pass
    return {}, before

def main():
    OUTPUT_CSV.parent.mkdir(exist_ok=True)
    rows = [r for r in csv.DictReader(open(LABELED_CSV, encoding="utf-8"))
            if r.get("split","").strip().lower() == "tune"]
    print(f"Found {len(rows)} tuning rows.")

    sheet_count = len(ws.get_all_records()) if USE_SHEET else 0
    if USE_SHEET:
        print(f"Sheet currently has {sheet_count} data rows.\n")

    fieldnames = ["row_id","sprint_id","team_name","submitted_by","comment_text","split",
                  "true_primary","true_sub","true_severity",
                  "pred_primary","pred_sub","pred_severity","pred_confidence",
                  "pred_insight","pred_status"]

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()

        for i, row in enumerate(rows, 1):
            print(f"[{i:02d}/{len(rows)}] {row['row_id']} – {row['comment_text'][:60]}…")
            fire(row)
            time.sleep(DELAY_SECONDS)

            pred = {}
            if USE_SHEET:
                sr, sheet_count = poll(sheet_count)
                if sr:
                    pred = {
                        "pred_primary":    sr.get("primary_category",""),
                        "pred_sub":        sr.get("sub_issue_tag",""),
                        "pred_severity":   sr.get("severity",""),
                        "pred_confidence": sr.get("confidence",""),
                        "pred_insight":    sr.get("actionable_insight",""),
                        "pred_status":     sr.get("status",""),
                    }

            tp = pred.get("pred_primary",""); ts = pred.get("pred_sub",""); tv = pred.get("pred_severity","")
            mp = "✓" if tp == row.get("primary_category","") else "✗"
            ms = "✓" if ts == row.get("sub_issue_tag","")    else "✗"
            mv = "✓" if tv == row.get("severity","")         else "✗"
            print(f"       category {mp}  sub-type {ms}  severity {mv}  conf={pred.get('pred_confidence','')}  status={pred.get('pred_status','')}")

            writer.writerow({
                "row_id": row["row_id"], "sprint_id": row["sprint_id"],
                "team_name": row["team_name"], "submitted_by": row.get("submitted_by","unknown"),
                "comment_text": row["comment_text"], "split": row["split"],
                "true_primary": row.get("primary_category",""),
                "true_sub": row.get("sub_issue_tag",""),
                "true_severity": row.get("severity",""),
                **pred,
            })
            out.flush()

    print(f"\nDone. Results saved to {OUTPUT_CSV}")
    print("Run  python evaluation/score_eval.py  to compute accuracy.")

if __name__ == "__main__":
    main()
