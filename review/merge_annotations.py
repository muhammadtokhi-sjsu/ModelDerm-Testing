#!/usr/bin/env python3
"""Merge the team's review exports into review/annotations.csv (step 4 of PLAN.md).

Run from the ModelDerm folder after teammates put their exports in review/:
    python review/merge_annotations.py                      # uses review/annotations_*.csv
    python review/merge_annotations.py a.csv b.csv          # or name the files

For each image the reviewed row wins over the AI draft; if two people reviewed the same image,
the most recent review wins and the conflict is listed. Prints how often reviewers changed the
AI draft, which is the agreement figure for the methods section.
"""
import collections, csv, glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
draft_path = os.path.join(HERE, "annotations_draft.csv")
out_path = os.path.join(HERE, "annotations.csv")
files = sys.argv[1:] or sorted(f for f in glob.glob(os.path.join(HERE, "annotations_*.csv"))
                               if os.path.basename(f) != "annotations_draft.csv")
if not files:
    sys.exit("no exports found: put annotations_<name>.csv files in review/ or pass them as arguments")

draft = {r["test_id"]: r for r in csv.DictReader(open(draft_path, newline="", encoding="utf-8"))}
best, conflicts = {}, []
for f in files:
    for r in csv.DictReader(open(f, newline="", encoding="utf-8")):
        if r.get("review_status", "ai_draft") == "ai_draft" or r["test_id"] not in draft:
            continue
        prev = best.get(r["test_id"])
        if prev and any(prev[k] != r[k] for k in ("body_part", "sharpness", "lighting", "framing", "label_suspect")):
            conflicts.append((r["test_id"], prev.get("reviewer", ""), r.get("reviewer", "")))
        if not prev or r.get("reviewed_at", "") >= prev.get("reviewed_at", ""):
            best[r["test_id"]] = r

cols = list(csv.DictReader(open(files[0], newline="", encoding="utf-8")).fieldnames)
rows = []
for tid, d in draft.items():
    r = best.get(tid)
    if r is None:
        r = {c: d.get(c, "") for c in cols}
        r.update(review_status="ai_draft", reviewer="", reviewed_at="", reviewer_note="")
    rows.append(r)
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); w.writerows(rows)

reviewed = [r for r in rows if r["review_status"] != "ai_draft"]
print(f"{len(files)} export(s): {', '.join(os.path.basename(f) for f in files)}")
print(f"{len(reviewed)} of {len(rows)} images reviewed -> {out_path}")
if reviewed:
    ch = sum(r["body_part"] != draft[r["test_id"]]["body_part"] for r in reviewed)
    print(f"body part: reviewers kept the AI draft for {len(reviewed) - ch} of {len(reviewed)} "
          f"({100 * (len(reviewed) - ch) / len(reviewed):.1f}%), changed {ch}")
    for conf in ("high", "low"):
        sub = [r for r in reviewed if draft[r["test_id"]]["confidence"] == conf]
        if sub:
            k = sum(r["body_part"] == draft[r["test_id"]]["body_part"] for r in sub)
            print(f"  {conf}-confidence drafts: {k}/{len(sub)} kept ({100 * k / len(sub):.1f}%)")
    by = collections.Counter(r.get("reviewer") or "(no name)" for r in reviewed)
    print("by reviewer:", dict(by))
left = collections.Counter(d["owner"] or "(none)" for t, d in draft.items() if t not in best)
if left:
    print("still to review:", dict(left))
for tid, a, b in conflicts:
    print(f"conflict on {tid}: {a or '?'} vs {b or '?'} (kept the most recent)")
