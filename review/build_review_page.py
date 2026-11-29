#!/usr/bin/env python3
"""Build review/annotate.html from review/annotations_draft.csv (step 4 of PLAN.md).

Run from the ModelDerm folder:
    python review/build_review_page.py

The page reads the images from ../upload3/ and embeds the draft values, so it works offline.
Diagnosis labels from out/study.csv are embedded only for images flagged for a label check.
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
draft = os.path.join(HERE, "annotations_draft.csv")
study = os.path.join(ROOT, "out", "study.csv")
template = os.path.join(HERE, "review_template.html")
out = os.path.join(HERE, "annotate.html")

labels = {r["test_id"]: r["label"] for r in csv.DictReader(open(study, newline="", encoding="utf-8"))}
rows = []
for r in csv.DictReader(open(draft, newline="", encoding="utf-8")):
    r.pop("framing_detail", None)
    r["label"] = labels.get(r["test_id"], "") if r.get("label_suspect", "no") != "no" else ""
    rows.append(r)
if not rows:
    sys.exit("no rows in annotations_draft.csv")
html = open(template, encoding="utf-8").read()
data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
open(out, "w", encoding="utf-8").write(html.replace("__DATA__", data))
print(f"{len(rows)} images -> {out}")
