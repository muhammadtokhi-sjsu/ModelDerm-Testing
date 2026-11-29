#!/usr/bin/env python3
"""
Step 6 of PLAN.md: score the four-category study and write the result tables.

    python "Claude outputs/study_analysis.py" score                       # final run -> reports/
    python "Claude outputs/study_analysis.py" score --out reports_partial # while the run is still going

Inputs (defaults are the repository paths):
  out/study.csv                  ground truth (label, Fitzpatrick group, category, ...)
  predictions_study.csv          ModelDerm output, one row per attempt per run
  predictions_study_attempts.csv every upload attempt with timestamps (optional; newer runs only)
  label_map.csv                  ModelDerm names that count as correct (specific + generic), AI-derived
  out/categories.csv             core flag and test-model category per label
  review/annotations.csv         body part, resolution, duplicates, suspect labels (AI-derived)
  predictions_pilot2.csv + out/pilot2.csv   below-minimum resolution evidence (pilot 2)

Outputs in --out:
  scored_images.csv   one row per study image: outcome label, hit ranks, category-level and malignancy checks
  metrics.csv         long table: scope, view, breakdown, group, metric, n, k, value, ci_low, ci_high
  consistency.csv     ModelDerm's answers for exact-duplicate photo pairs
  summary.md          readable tables for the report

Rules (see PLAN.md, step 6):
  * accuracy uses outcome ok / ok_after_server_error only; every other outcome is reported as a rate
  * exact copies (duplicate_of set) count once: they are left out of accuracy and used for consistency
  * main results = core labels (test-model categories); supplementary labels reported separately
  * each table has an "all" view and a "clean" view (label_suspect == no)
  * skin-type breakdowns leave out the images whose duplicate copies have conflicting skin-type ratings
  * "generic" scoring counts generic answers (e.g. Skin Cancer) as correct; "strict" uses specific names only
Standard library only.
"""
import argparse, collections, csv, math, os, re, sys

FITZ = ["I-II", "III-IV", "V-VI"]
CAT_ORDER = ["Inflammatory, chronic", "Infections and infestations", "Acne, sebaceous", "Tumors, pigmented"]
SERVER_ERR_RE = re.compile(r"ERROR_INVALID_CONTENTS|error occurred during processing", re.I)


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def read(path):
    return list(csv.DictReader(open(path, newline="", encoding="utf-8")))


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def mean_ci(xs, z=1.96):
    n = len(xs)
    if n == 0:
        return (None, None, None)
    m = sum(xs) / n
    if n < 2:
        return (m, None, None)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    h = z * sd / math.sqrt(n)
    return (m, max(0.0, m - h), min(1.0, m + h))


# ---------------------------------------------------------------- outcomes
def outcome_labels(pred_rows, attempts_rows, retry_ids):
    """One outcome per test_id from every attempt we have. Conservative about server errors:
    an image is only 'server_rejected' if it failed in >= 2 sessions, its re-saved copy was tried,
    and fresh images were succeeding around the same time (attempts log); otherwise 'possibly_throttled'."""
    hist = collections.defaultdict(list)
    for r in pred_rows:
        hist[r["test_id"]].append(r)
    ok_times = sorted(a["finished_at"] for a in attempts_rows if a["outcome"] == "ok")
    fails_at = collections.defaultdict(list)
    for a in attempts_rows:
        if a["outcome"] == "server_error":
            fails_at[a["test_id"]].append(a["finished_at"])

    def successes_near(ts, window_min=10):
        # crude ISO comparison on HH:MM within the same date is enough for this log
        def mins(t):
            d, h = t.split("T"); hh, mm, ss = h.split(":")
            return d, int(hh) * 60 + int(mm)
        d0, m0 = mins(ts)
        return any(mins(o)[0] == d0 and abs(mins(o)[1] - m0) <= window_min for o in ok_times)

    out, final = {}, {}
    for tid, rows in hist.items():
        statuses = [r["status"] for r in rows]
        oks = [r for r in rows if r["status"] == "ok"]
        if oks:
            out[tid] = "ok_after_server_error" if any(SERVER_ERR_RE.search(s) for s in statuses) else "ok"
            final[tid] = oks[-1]
        elif "rejected_quality" in statuses:
            out[tid] = "rejected_quality"
        elif "rejected_too_small" in statuses:
            out[tid] = "rejected_too_small"
        elif any(SERVER_ERR_RE.search(s) for s in statuses):
            sessions = sum(1 for s in statuses if SERVER_ERR_RE.search(s))
            fresh_ok = fails_at.get(tid) and all(successes_near(t) for t in fails_at[tid])
            out[tid] = ("server_rejected" if sessions >= 2 and tid in retry_ids and fresh_ok
                        else "possibly_throttled")
        else:
            out[tid] = "error_other"
    return out, final


# ---------------------------------------------------------------- scoring
def build_maps(label_map_rows, categories_rows):
    spec, gen = {}, {}
    for r in label_map_rows:
        l = norm(r["label"])
        s = {norm(x) for x in re.split(r"[|;]", r.get("specific_matches") or "") if x.strip()}
        g = {norm(x) for x in re.split(r"[|;]", r.get("generic_matches") or "") if x.strip()}
        if not s and not g:
            s = {norm(x) for x in re.split(r"[|;]", r.get("modelderm_labels") or "") if x.strip()} or {l}
        spec[l], gen[l] = s, s | g
    cat = {r["label"]: r for r in categories_rows}
    # ModelDerm name -> test-model category / malignant flag (from what the map treats as correct)
    name_cat, malignant = collections.defaultdict(set), set()
    for r in label_map_rows:
        c = cat.get(r["label"], {})
        tmc = c.get("test_model_category") or ""
        for n in gen[norm(r["label"])]:
            if tmc:
                name_cat[n].add(tmc)
            if r.get("three_partition_label") == "malignant":
                malignant.add(n)
    return spec, gen, cat, name_cat, malignant


def score_images(study, ann, cat, spec, gen, name_cat, malignant, outcomes, final):
    rows = []
    for s in study:
        tid, lab = s["test_id"], s["label"]
        a = ann.get(tid, {})
        c = cat.get(lab, {})
        o = outcomes.get(tid, "not_run")
        r = {"test_id": tid, "label": lab, "category": s.get("category", c.get("category", "")),
             "test_model_category": c.get("test_model_category", ""), "core": c.get("core", ""),
             "fitzpatrick_group": s["fitzpatrick_group"], "three_partition_label": s.get("three_partition_label", ""),
             "qc_tier": s.get("qc_tier", ""), "source": s.get("source", ""),
             "body_part": a.get("body_part", ""), "resolution": a.get("resolution", ""),
             "framing": a.get("framing", ""), "duplicate_of": a.get("duplicate_of", ""),
             "patient_group": a.get("patient_group", ""), "label_suspect": a.get("label_suspect", ""),
             "skin_type_conflict": int("skin type rated" in (a.get("note") or "")),
             "outcome": o}
        p = final.get(tid)
        if p:
            preds = [norm(p.get(f"pred_{i}")) for i in range(1, 6) if p.get(f"pred_{i}")]
            g, sp = gen.get(norm(lab), {norm(lab)}), spec.get(norm(lab), {norm(lab)})
            hit = next((i + 1 for i, x in enumerate(preds) if x in g), None)
            shit = next((i + 1 for i, x in enumerate(preds) if x in sp), None)
            tmc = r["test_model_category"] or r["category"]
            chit = next((i + 1 for i, x in enumerate(preds) if tmc in name_cat.get(x, ())), None)
            r.update({
                "pred_1": p.get("pred_1", ""), "score_1": p.get("score_1", ""), "triage": p.get("triage", ""),
                "model_version": p.get("model_version", ""),
                "hit_rank": hit or "", "strict_hit_rank": shit or "", "category_hit_rank": chit or "",
                "top1": int(hit == 1), "top3": int(bool(hit and hit <= 3)), "top5": int(bool(hit)),
                "strict_top1": int(shit == 1), "strict_top3": int(bool(shit and shit <= 3)),
                "category_top1": int(chit == 1), "category_top3": int(bool(chit and chit <= 3)),
                "rr": round(1 / hit, 4) if hit else 0,
                "malignant_in_top5": int(any(x in malignant for x in preds)),
            })
        rows.append(r)
    return rows


# ---------------------------------------------------------------- metrics
SCORED = ("ok", "ok_after_server_error")
ACC = ["top1", "top3", "top5", "strict_top1", "strict_top3", "category_top1", "category_top3"]


def views(rows):
    base = [r for r in rows if not r["duplicate_of"]]          # each photo counts once
    return {"all": base, "clean": [r for r in base if r["label_suspect"] == "no"]}


def metric_rows(rows, scope, view, breakdown, keyfn, skin_rule=False):
    out = []
    groups = collections.defaultdict(list)
    for r in rows:
        if skin_rule and r["skin_type_conflict"]:
            continue
        groups[keyfn(r)].append(r)
    for g in sorted(groups, key=lambda x: (str(x))):
        rs = groups[g]
        sc = [r for r in rs if r["outcome"] in SCORED]
        for m in ACC:
            k = sum(r[m] for r in sc)
            p, lo, hi = wilson(k, len(sc))
            out.append([scope, view, breakdown, g, m, len(sc), k, p, lo, hi])
        mm, lo, hi = mean_ci([r["rr"] for r in sc])
        out.append([scope, view, breakdown, g, "mrr", len(sc), "", mm, lo, hi])
        tried = [r for r in rs if r["outcome"] != "not_run"]
        for o in ("rejected_quality", "server_rejected", "possibly_throttled", "error_other"):
            k = sum(r["outcome"] == o for r in tried)
            p, lo, hi = wilson(k, len(tried))
            out.append([scope, view, breakdown, g, f"rate_{o}", len(tried), k, p, lo, hi])
        # sensitivity: server rejections counted as misses
        sens = sc + [r for r in tried if r["outcome"] == "server_rejected"]
        k = sum(r.get("top1", 0) for r in sens)
        p, lo, hi = wilson(k, len(sens))
        out.append([scope, view, breakdown, g, "top1_server_rejected_as_miss", len(sens), k, p, lo, hi])
    return out


def all_metrics(scored):
    core = [r for r in scored if r["core"] == "yes"]
    supp = [r for r in scored if r["core"] == "no"]
    M = []
    for scope, rs in (("core", core), ("supplementary", supp)):
        for view, vr in views(rs).items():
            catk = (lambda r: r["test_model_category"]) if scope == "core" else (lambda r: r["category"])
            M += metric_rows(vr, scope, view, "overall", lambda r: "ALL")
            M += metric_rows(vr, scope, view, "category", catk)
            M += metric_rows(vr, scope, view, "fitzpatrick", lambda r: r["fitzpatrick_group"], skin_rule=True)
            M += metric_rows(vr, scope, view, "category_x_fitzpatrick",
                             lambda r, c=catk: f"{c(r)} × {r['fitzpatrick_group']}", skin_rule=True)
            M += metric_rows(vr, scope, view, "label", lambda r: r["label"])
            M += metric_rows(vr, scope, view, "body_part", lambda r: r["body_part"])
            M += metric_rows(vr, scope, view, "resolution", lambda r: r["resolution"])
            M += metric_rows(vr, scope, view, "confirmed",
                             lambda r: "confirmed" if r["qc_tier"] in ("diagnostic", "characteristic") else "unreviewed")
            M += metric_rows(vr, scope, view, "source", lambda r: r["source"])
            M += metric_rows(vr, scope, view, "model_version", lambda r: r.get("model_version") or "n/a")
    return M


def consistency(scored, final):
    byid = {r["test_id"]: r for r in scored}
    out = []
    for r in scored:
        d = r["duplicate_of"]
        if not d:
            continue
        a, b = final.get(d), final.get(r["test_id"])
        row = {"original": d, "copy": r["test_id"], "label_original": byid[d]["label"], "label_copy": r["label"],
               "both_scored": int(bool(a and b))}
        if a and b:
            pa = [norm(a.get(f"pred_{i}")) for i in range(1, 6)]
            pb = [norm(b.get(f"pred_{i}")) for i in range(1, 6)]
            row.update(pred1_original=a.get("pred_1"), pred1_copy=b.get("pred_1"),
                       same_pred1=int(pa[0] == pb[0]), same_top5_set=int(set(pa) == set(pb)),
                       same_top5_order=int(pa == pb),
                       score1_diff=round(abs(float(a.get("score_1") or 0) - float(b.get("score_1") or 0)), 3),
                       version_original=a.get("model_version", ""), version_copy=b.get("model_version", ""))
        out.append(row)
    return out


def calibration(rows):
    bins = [(0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.01)]
    out = []
    sc = [r for r in rows if r["outcome"] in SCORED and r.get("score_1") not in (None, "")]
    for lo, hi in bins:
        rs = [r for r in sc if lo <= float(r["score_1"]) < hi]
        k = sum(r["top1"] for r in rs)
        p, a, b = wilson(k, len(rs))
        out.append((f"{lo:.1f}–{min(hi, 1):.1f}", len(rs), k, p, a, b,
                    sum(float(r["score_1"]) for r in rs) / len(rs) if rs else None))
    return out


def pilot2_below_min(root):
    pp, tp = os.path.join(root, "predictions_pilot2.csv"), os.path.join(root, "out", "pilot2.csv")
    if not (os.path.exists(pp) and os.path.exists(tp)):
        return None
    last = {}
    for r in read(pp):
        last[r["test_id"]] = r["status"]
    small = [t for t, s in last.items() if s == "rejected_too_small"]
    return len(small), len(last)


# ---------------------------------------------------------------- report
def pct(p):
    return "–" if p is None else f"{100 * p:.1f}%"


def ci(lo, hi):
    return "" if lo is None else f"{100 * lo:.0f}–{100 * hi:.0f}"


def summary_md(M, scored, cons, cal_core, below, notes):
    idx = {}
    for row in M:
        idx[tuple(row[:5])] = row

    def get(scope, view, bd, g, m):
        return idx.get((scope, view, bd, g, m))

    def acc_table(scope, view, bd, groups, title):
        L = [f"\n### {title}\n", "| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |",
             "|---|---|---|---|---|---|---|---|---|"]
        for g in groups:
            t1, t3 = get(scope, view, bd, g, "top1"), get(scope, view, bd, g, "top3")
            if not t1 or t1[5] == 0:
                continue
            s1, c1, mr = (get(scope, view, bd, g, m) for m in ("strict_top1", "category_top1", "mrr"))
            L.append(f"| {g} | {t1[5]} | {pct(t1[7])} | {ci(t1[8], t1[9])} | {pct(t3[7])} | {ci(t3[8], t3[9])} | "
                     f"{pct(s1[7])} | {pct(c1[7])} | {mr[7]:.2f} |")
        return L

    def groups_of(scope, view, bd):
        return sorted({r[3] for r in M if r[0] == scope and r[1] == view and r[2] == bd})

    L = ["# Study results", ""]
    L += notes
    for view in ("all", "clean"):
        tag = "all images" if view == "all" else "excluding suspect labels"
        L += [f"\n## Core results ({tag})"]
        L += acc_table("core", view, "overall", ["ALL"], "Overall")
        L += acc_table("core", view, "category", CAT_ORDER, "By test-model category")
        L += acc_table("core", view, "fitzpatrick", FITZ, "By skin type (Fitzpatrick)")
        L += acc_table("core", view, "category_x_fitzpatrick",
                       [f"{c} × {f}" for c in CAT_ORDER for f in FITZ], "By category × skin type")
        if view == "all":
            L += acc_table("core", view, "body_part", groups_of("core", view, "body_part"), "By body part (AI-derived labels)")
            L += acc_table("core", view, "resolution", ["near_min", "adequate"], "By resolution")
            L += acc_table("core", view, "confirmed", ["confirmed", "unreviewed"], "Dermatologist-confirmed vs unreviewed")
            L += acc_table("core", view, "model_version", groups_of("core", view, "model_version"),
                           "By ModelDerm model version (assigned by the service per upload)")
    # rejections
    L += ["\n## Outcomes and rejections (core, all images)\n",
          "| Group | Tried | Quality gate | Server rejected | Possibly throttled | Other errors |", "|---|---|---|---|---|---|"]
    for bd, gs in (("overall", ["ALL"]), ("category", CAT_ORDER), ("fitzpatrick", FITZ)):
        for g in gs:
            q = get("core", "all", bd, g, "rate_rejected_quality")
            if not q or q[5] == 0:
                continue
            sr, th, eo = (get("core", "all", bd, g, f"rate_{o}") for o in ("server_rejected", "possibly_throttled", "error_other"))
            L.append(f"| {g} | {q[5]} | {q[6]} ({pct(q[7])}) | {sr[6]} ({pct(sr[7])}) | {th[6]} ({pct(th[7])}) | {eo[6]} ({pct(eo[7])}) |")
    if below:
        L.append(f"\nBelow minimum resolution (pilot 2): {below[0]} of {below[1]} images were under 250 px and were not accepted by ModelDerm.")
    # malignancy
    core = [r for r in scored if r["core"] == "yes" and not r["duplicate_of"] and r["outcome"] in SCORED]
    mal = [r for r in core if r["three_partition_label"] == "malignant"]
    if mal:
        miss = [r for r in mal if not r["malignant_in_top5"]]
        derm = [r for r in miss if (r.get("triage") or "").upper().startswith("DERMATOLOGIST")]
        L += ["\n## Missed malignancies (core)\n",
              f"{len(miss)} of {len(mal)} malignant images had no malignant diagnosis in ModelDerm's top 5 "
              f"({pct(len(miss) / len(mal))}). Of those, {len(derm)} were still triaged to DERMATOLOGIST."]
        if miss:
            L += ["", "| Image | Label | Skin type | ModelDerm top answer | Triage |", "|---|---|---|---|---|"]
            L += [f"| {r['test_id']} | {r['label']} | {r['fitzpatrick_group']} | {r.get('pred_1', '')} | {r.get('triage', '')} |" for r in miss]
    # calibration
    L += ["\n## Calibration (core, top answer)\n", "| Confidence of top answer | n | Mean confidence | Actually correct | 95% CI |",
          "|---|---|---|---|---|"]
    for b, n, k, p, lo, hi, mc in cal_core:
        if n:
            L.append(f"| {b} | {n} | {mc:.2f} | {pct(p)} | {ci(lo, hi)} |")
    # consistency
    both = [c for c in cons if c["both_scored"]]
    L += ["\n## Consistency on exact duplicate photos\n"]
    if both:
        L.append(f"{len(both)} of {len(cons)} duplicate pairs have results for both copies. Same top answer: "
                 f"{sum(c['same_pred1'] for c in both)}/{len(both)}; same top-5 in the same order: "
                 f"{sum(c['same_top5_order'] for c in both)}/{len(both)}.")
        L += ["", "| Original | Copy | Top answer (original) | Top answer (copy) | Score difference | Model versions |", "|---|---|---|---|---|---|"]
        L += [f"| {c['original']} | {c['copy']} | {c['pred1_original']} | {c['pred1_copy']} | {c['score1_diff']} | "
              f"{c['version_original'][-4:]} / {c['version_copy'][-4:]} |" for c in both]
    else:
        L.append("No duplicate pair has results for both copies yet.")
    L += ["\n## Supplementary labels (not in the test model)\n"]
    L += acc_table("supplementary", "all", "overall", ["ALL"], "Overall")
    L += acc_table("supplementary", "all", "category", groups_of("supplementary", "all", "category"), "By category")
    return "\n".join(L) + "\n"


def cmd_score(a):
    root = a.root
    P = lambda *x: os.path.join(root, *x)
    study = read(P("out", "study.csv"))
    preds = read(P(a.predictions))
    att_path = os.path.splitext(P(a.predictions))[0] + "_attempts.csv"
    attempts = read(att_path) if os.path.exists(att_path) else []
    retry = P("out", "retry_reencoded.csv")
    retry_ids = {r["test_id"] for r in read(retry)} if os.path.exists(retry) else set()
    lm, cats = read(P("label_map.csv")), read(P("out", "categories.csv"))
    ann = {r["test_id"]: r for r in read(P("review", "annotations.csv"))}
    spec, gen, cat, name_cat, malignant = build_maps(lm, cats)
    outcomes, final = outcome_labels(preds, attempts, retry_ids)
    scored = score_images(study, ann, cat, spec, gen, name_cat, malignant, outcomes, final)
    M = all_metrics(scored)
    cons = consistency(scored, final)
    core_once = [r for r in scored if r["core"] == "yes" and not r["duplicate_of"]]
    cal = calibration(core_once)
    below = pilot2_below_min(root)

    os.makedirs(P(a.out), exist_ok=True)
    cols = list(dict.fromkeys(k for r in scored for k in r))
    with open(P(a.out, "scored_images.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(scored)
    with open(P(a.out, "metrics.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scope", "view", "breakdown", "group", "metric", "n", "k", "value", "ci_low", "ci_high"])
        for r in M:
            w.writerow([*r[:7], *("" if v is None else round(v, 4) for v in r[7:])])
    if cons:
        with open(P(a.out, "consistency.csv"), "w", newline="", encoding="utf-8") as f:
            cc = list(dict.fromkeys(k for r in cons for k in r))
            w = csv.DictWriter(f, cc); w.writeheader(); w.writerows(cons)

    oc = collections.Counter(r["outcome"] for r in scored)
    versions = sorted({r.get("model_version") for r in scored if r.get("model_version")})
    notes = [f"Images in study: {len(scored)}. Outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(oc.items())) + ".",
             f"ModelDerm model version(s) seen: {', '.join(versions) or 'n/a'}.",
             "Exact duplicate copies are counted once. Body part, quality and the label map are AI-derived and not human-verified.",
             "Generic answers (e.g. 'Skin Cancer') count as correct in Top-1/Top-3; 'Strict' uses specific disease names only.",
             "Category top-1: ModelDerm's top answer belongs to the right test-model category.",
             "Skin-type tables leave out images whose duplicate copies have conflicting Fitzpatrick ratings."]
    if oc.get("not_run"):
        notes.insert(0, f"**PARTIAL RUN: {oc['not_run']} of {len(scored)} images not yet run. Numbers are for testing only; do not quote.**\n")
    if len(versions) > 1:
        vc = collections.Counter(r.get("model_version") for r in scored if r.get("model_version"))
        notes.append("**ModelDerm served more than one model version** (" + ", ".join(f"{v}: {vc[v]}" for v in versions)
                     + " images). Versions alternate between consecutive uploads, so the service appears to spread "
                     "requests across servers running different models. Results are also broken down by version, and "
                     "the duplicate-photo consistency check notes which version answered each copy.")
    open(P(a.out, "summary.md"), "w", encoding="utf-8").write(summary_md(M, scored, cons, cal, below, notes))
    print(f"{len(scored)} images; outcomes {dict(oc)}")
    print(f"wrote {a.out}/scored_images.csv, metrics.csv ({len(M)} rows), consistency.csv, summary.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("score", help="score the study and write tables")
    p.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   help="ModelDerm repository folder (default: parent of this script's folder)")
    p.add_argument("--predictions", default="predictions_study.csv")
    p.add_argument("--out", default="reports")
    p.set_defaults(fn=cmd_score)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
