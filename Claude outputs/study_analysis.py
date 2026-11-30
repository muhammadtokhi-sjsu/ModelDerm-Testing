#!/usr/bin/env python3
"""
Step 6 of PLAN.md: score the four-category study and write the result tables.

    python "Claude outputs/study_analysis.py" score                       # final run -> reports/
    python "Claude outputs/study_analysis.py" score --out reports_partial # while the run is still going
    python "Claude outputs/study_analysis.py" validate [--out reports_partial]   # step 7 pass/fail rules
    python "Claude outputs/study_analysis.py" report [--out reports_partial]     # step 8 PNG charts
    python "Claude outputs/study_analysis.py" dashboard [--out reports_partial]  # step 9 interactive dashboard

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


# ---------------------------------------------------------------- edited-image condition test (step 3b)
EDIT_ORDER = ["original_repeat", "slight_blur", "blurry", "dark", "overexposed", "cut_off"]
EDIT_NAMES = {"original_main": "Original (main run)", "original_repeat": "Unchanged copy", "slight_blur": "Slight blur",
              "blurry": "Blurry", "dark": "Dark", "overexposed": "Overexposed", "cut_off": "Lesion cut off at edge"}
USABLE = SCORED + ("rejected_quality",)   # an answer, or ModelDerm's own refusal: both show what the edit did


def diff_ci(xs, z=1.96, bound=None):
    """Mean of paired differences with a normal-approximation 95% interval, kept within +/- bound if given."""
    n = len(xs)
    if n == 0:
        return (None, None, None)
    m = sum(xs) / n
    if n < 2:
        return (m, None, None)
    h = z * math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) / math.sqrt(n)
    lo, hi = m - h, m + h
    if bound is not None:
        lo, hi = max(-bound, lo), min(bound, hi)
    return (m, lo, hi)


def _hit(p, names):
    preds = [norm(p.get(f"pred_{i}")) for i in range(1, 6) if p.get(f"pred_{i}")]
    return next((i + 1 for i, x in enumerate(preds) if x in names), None)


def _score_at(p, rank):
    try:
        return float(p.get(f"score_{rank}") or 0) if rank else 0.0
    except ValueError:
        return 0.0


def _signed(v, lo=None, hi=None, unit="pp"):
    if v is None:
        return "–"
    f = (lambda x: f"{100 * x:+.0f}") if unit == "pp" else (lambda x: f"{x:+.2f}")
    return f"{f(v)}{' pp' if unit == 'pp' else ''}" + (f" ({f(lo)} to {f(hi)})" if lo is not None else "")


def edits_analysis(root, edits_csv, edits_pred, spec, gen, base_final=None):
    """Score the edited copies (step 3b) against two no-change references. Returns (rows, metric rows, markdown) or None.

    * Original (main run): the base photo's own result in the main study (earlier session).
    * Unchanged copy: the same photo uploaded again, unedited, in the same session as the edits.
    'Correct' counts a quality-gate refusal as a miss, because the edit stopped ModelDerm from answering.
    'Still correct' (kept from the first version) uses answered images only.
    Changes 'vs unchanged' are paired per photo: edited copy minus unchanged copy, so session and
    model-version noise largely cancels out."""
    if not (os.path.exists(edits_csv) and os.path.exists(edits_pred)):
        return None
    base_final = base_final or {}
    E = read(edits_csv)
    preds = read(edits_pred)
    att = os.path.splitext(edits_pred)[0] + "_attempts.csv"
    outcomes, final = outcome_labels(preds, read(att) if os.path.exists(att) else [], set())
    rows = []
    for e in E:
        o = outcomes.get(e["test_id"], "not_run")
        g = gen.get(norm(e["label"]), {norm(e["label"])})
        sp = spec.get(norm(e["label"]), {norm(e["label"])})
        r = {"test_id": e["test_id"], "base_test_id": e["base_test_id"], "edit": e["edit"], "label": e["label"],
             "test_model_category": e["test_model_category"], "fitzpatrick_group": e["fitzpatrick_group"],
             "body_part": e.get("body_part", ""), "base_criterion": e["base_criterion"],
             "base_hit_rank": e["base_hit_rank"], "base_score_1": e["base_score_1"],
             "base_model_version": e["base_model_version"], "outcome": o}
        bp = base_final.get(e["base_test_id"])
        if bp:   # the base photo's main-run answer, scored the same way
            bh, bs = _hit(bp, g), _hit(bp, sp)
            r.update(base_top1=int(bh == 1), base_top3=int(bool(bh and bh <= 3)), base_strict_top1=int(bs == 1),
                     base_strict_top3=int(bool(bs and bs <= 3)), base_correct_conf=round(_score_at(bp, bh), 3),
                     base_strict_correct_conf=round(_score_at(bp, bs), 3))
        p = final.get(e["test_id"])
        if p:
            hit, shit = _hit(p, g), _hit(p, sp)
            br = int(e["base_hit_rank"]) if str(e["base_hit_rank"]).isdigit() else None
            r.update(pred_1=p.get("pred_1", ""), score_1=p.get("score_1", ""), model_version=p.get("model_version", ""),
                     hit_rank=hit or "", strict_hit_rank=shit or "",
                     top1=int(hit == 1), top3=int(bool(hit and hit <= 3)),
                     strict_top1=int(shit == 1), strict_top3=int(bool(shit and shit <= 3)),
                     correct_conf=round(_score_at(p, hit), 3), strict_correct_conf=round(_score_at(p, shit), 3),
                     rank_change=((hit or 6) - br) if br else "",
                     score_change=(round(float(p["score_1"]) - float(e["base_score_1"]), 3)
                                   if p.get("score_1") and e.get("base_score_1") else ""),
                     same_version_as_base=int(p.get("model_version", "") == e["base_model_version"]))
        if o in USABLE:   # a refusal is a miss: no answer, rank 6 (outside the top 5), no confidence
            ok = o in SCORED
            r.update(correct_top1=r["top1"] if ok else 0, correct_top3=r["top3"] if ok else 0,
                     eff_rank=(r["hit_rank"] or 6) if ok else 6, eff_conf=r["correct_conf"] if ok else 0.0)
        rows.append(r)

    # pair every edited copy with the unchanged copy of the same photo
    rep = {r["base_test_id"]: r for r in rows if r["edit"] == "original_repeat" and "correct_top1" in r}
    for r in rows:
        u = rep.get(r["base_test_id"])
        if r["edit"] != "original_repeat" and u and "correct_top1" in r:
            r.update(d_top1_vs_unchanged=r["correct_top1"] - u["correct_top1"],
                     d_top3_vs_unchanged=r["correct_top3"] - u["correct_top3"],
                     d_rank_vs_unchanged=r["eff_rank"] - u["eff_rank"],
                     d_conf_vs_unchanged=round(r["eff_conf"] - u["eff_conf"], 3))

    M = []
    def put(sub, group, name, n, k, est):
        M.append(["edits", "all", sub, group, name, n, k, *est])

    def add(group, sub, rs):
        tried = [r for r in rs if r["outcome"] != "not_run"]
        sc = [r for r in tried if r["outcome"] in SCORED]
        us = [r for r in tried if r["outcome"] in USABLE]
        t1 = [r for r in sc if r["base_criterion"] == "top1_correct"]
        for name, k, n in (("still_top1", sum(r["top1"] for r in t1), len(t1)),
                           ("still_top3", sum(r["top3"] for r in sc), len(sc)),
                           ("correct_top1", sum(r["correct_top1"] for r in us), len(us)),
                           ("correct_top3", sum(r["correct_top3"] for r in us), len(us)),
                           ("strict_correct_top1", sum(r["strict_top1"] if r["outcome"] in SCORED else 0 for r in us), len(us)),
                           ("rate_rejected_quality", sum(r["outcome"] == "rejected_quality" for r in tried), len(tried)),
                           ("rate_possibly_throttled", sum(r["outcome"] == "possibly_throttled" for r in tried), len(tried))):
            put(sub, group, name, n, k, wilson(k, n))
        rc = [r["rank_change"] for r in sc if r.get("rank_change") != ""]
        scg = [r["score_change"] for r in sc if r.get("score_change") != ""]
        put(sub, group, "mean_rank_change", len(rc), "", (sum(rc) / len(rc) if rc else None, None, None))
        put(sub, group, "mean_confidence_change", len(scg), "", (sum(scg) / len(scg) if scg else None, None, None))
        put(sub, group, "mean_correct_confidence", len(us), "", mean_ci([r["eff_conf"] for r in us]))
        for key, name in (("d_top1_vs_unchanged", "delta_top1_vs_unchanged"), ("d_top3_vs_unchanged", "delta_top3_vs_unchanged"),
                          ("d_rank_vs_unchanged", "delta_rank_vs_unchanged"),
                          ("d_conf_vs_unchanged", "delta_confidence_vs_unchanged")):
            xs = [r[key] for r in us if key in r]
            if xs:
                put(sub, group, name, len(xs), "", diff_ci(xs, bound=None if "rank" in key else 1.0))

    def add_main(group, sub, rs):   # the base photos' own main-run result: no edit, earlier session
        bs = list({r["base_test_id"]: r for r in rs if "base_top1" in r}.values())
        if not bs:
            return
        for name in ("top1", "top3"):
            k = sum(r[f"base_{name}"] for r in bs)
            put(sub, group, f"correct_{name}", len(bs), k, wilson(k, len(bs)))
        k = sum(r["base_strict_top1"] for r in bs)
        put(sub, group, "strict_correct_top1", len(bs), k, wilson(k, len(bs)))
        put(sub, group, "mean_correct_confidence", len(bs), "", mean_ci([r["base_correct_conf"] for r in bs]))

    edits_present = [e for e in EDIT_ORDER if any(r["edit"] == e for r in rows)]
    subsets = [("edit", "", lambda r: True)]
    subsets += [("edit_x_category", f" × {c}", (lambda c: lambda r: r["test_model_category"] == c)(c)) for c in CAT_ORDER]
    subsets += [("edit_x_fitzpatrick", f" × {f}", (lambda f: lambda r: r["fitzpatrick_group"] == f)(f)) for f in FITZ]
    for sb, suffix, keep in subsets:
        rs_all = [r for r in rows if keep(r)]
        if not rs_all:
            continue
        add_main("original_main" + suffix, sb, rs_all)
        for e in edits_present:
            rs = [r for r in rs_all if r["edit"] == e]
            if rs:
                add(e + suffix, sb, rs)

    idx = {(m[2], m[3], m[4]): m for m in M}
    oc = collections.Counter(r["outcome"] for r in rows)
    bases = sorted({r["base_test_id"] for r in rows})
    crit = collections.Counter(next(r["base_criterion"] for r in rows if r["base_test_id"] == b) for b in bases)
    L = ["\n## Edited-image condition test (step 3b)\n",
         f"{len(bases)} base images ({crit.get('top1_correct', 0)} with ModelDerm's top answer correct, "
         f"{crit.get('top3_correct', 0)} with the correct answer in its top 3), each uploaded with one controlled change. "
         f"Outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(oc.items())) + ".",
         "\"Still correct\" uses only bases whose top answer was correct, so 100% means the change made no difference. "
         "Rank change: positions the correct answer moved compared with the main run (positive = worse; not in the top 5 counts as 6). "
         "Synthetic edits show sensitivity to each condition, not how often it happens in real use.",
         "", "| Condition | Sent | Quality gate | Still correct (top-1) | 95% CI | Still in top 3 | Mean rank change | Mean confidence change |",
         "|---|---|---|---|---|---|---|---|"]
    for e in edits_present:
        q, t1, t3 = idx[("edit", e, "rate_rejected_quality")], idx[("edit", e, "still_top1")], idx[("edit", e, "still_top3")]
        rc, cc = idx[("edit", e, "mean_rank_change")], idx[("edit", e, "mean_confidence_change")]
        L.append(f"| {EDIT_NAMES[e]} | {q[5]} | {q[6]} ({pct(q[7])}) | {pct(t1[7])} (n={t1[5]}) | {ci(t1[8], t1[9])} | "
                 f"{pct(t3[7])} | {'–' if rc[7] is None else f'{rc[7]:+.2f}'} | {'–' if cc[7] is None else f'{cc[7]:+.2f}'} |")

    # compared with no change
    L += ["", "### Compared with no change\n",
          "Two references: **Original (main run)**, each photo's own result in the main study, and **Unchanged copy**, "
          "the same photo uploaded again without edits in the same session as the edited copies. "
          "Here a quality-gate refusal counts as a miss, because the edit stopped ModelDerm from answering. "
          "Changes are paired per photo (edited copy minus unchanged copy), so session and model-version noise largely cancels out. "
          "pp = percentage points; rank: positive = the correct answer moved down (6 = not in the top 5 or refused); "
          "confidence: the score ModelDerm gave the correct answer (0 if it was not listed), in points.",
          "", "| Condition | Correct (top-1) | 95% CI | Correct (top-3) | Change in top-1 vs unchanged | Change in top-3 | "
              "Change in rank | Change in confidence | Pairs |",
          "|---|---|---|---|---|---|---|---|---|"]
    for g in ["original_main"] + edits_present:
        c1, c3 = idx.get(("edit", g, "correct_top1")), idx.get(("edit", g, "correct_top3"))
        if not c1:
            continue
        d = {k: idx.get(("edit", g, f"delta_{k}_vs_unchanged")) for k in ("top1", "top3", "rank", "confidence")}
        if g in ("original_main", "original_repeat"):
            dd = ["reference"] * 4 if g == "original_repeat" else ["–"] * 4
            pairs = "–"
        else:
            dd = [_signed(*(d["top1"] or [None] * 10)[7:10]), _signed(*(d["top3"] or [None] * 10)[7:10]),
                  _signed(*(d["rank"] or [None] * 10)[7:10], unit="num"),
                  _signed(*(d["confidence"] or [None] * 10)[7:10])]
            pairs = d["top1"][5] if d["top1"] else 0
        L.append(f"| {EDIT_NAMES[g]} | {pct(c1[7])} (n={c1[5]}) | {ci(c1[8], c1[9])} | {pct(c3[7])} | "
                 + " | ".join(dd) + f" | {pairs} |")
    worst = sorted((idx[("edit", e, "delta_top1_vs_unchanged")][7], e) for e in edits_present
                   if ("edit", e, "delta_top1_vs_unchanged") in idx and idx[("edit", e, "delta_top1_vs_unchanged")][7] is not None)
    if worst and worst[0][0] < 0:
        L.append(f"\nLargest drop in top-1 accuracy compared with the unchanged copy: **{EDIT_NAMES[worst[0][1]]}** "
                 f"({_signed(worst[0][0])}). Per category and skin type: `edits_metrics.csv` (breakdowns edit_x_category, "
                 f"edit_x_fitzpatrick) and charts 15–16.")
    vs = [r for r in rows if r["outcome"] in SCORED and r.get("same_version_as_base") != ""]
    if vs:
        same = sum(r["same_version_as_base"] for r in vs)
        if same == len(vs):
            L.append(f"\nAll {len(vs)} edited images were answered by the same model version as their base.")
        else:
            L.append(f"\n{same} of {len(vs)} edited images were answered by the same model version as their base; the other "
                     f"{len(vs) - same} by a different version, which adds noise to the comparison with the main run"
                     + (" (the unchanged copies show how much)." if "original_repeat" in edits_present else "."))
    if oc.get("not_run"):
        L.insert(1, f"**PARTIAL: {oc['not_run']} of {len(rows)} edited images not yet run. Testing only; do not quote.**\n")
    return rows, M, "\n".join(L) + "\n"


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
    md = summary_md(M, scored, cons, cal, below, notes)
    ed = edits_analysis(root, P(a.edits_csv), P(a.edits_predictions), spec, gen, base_final=final)
    if ed:
        erows, EM, emd = ed
        md += emd
        ec = list(dict.fromkeys(k for r in erows for k in r))
        with open(P(a.out, "edits_scored.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, ec); w.writeheader(); w.writerows(erows)
        with open(P(a.out, "edits_metrics.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["scope", "view", "breakdown", "group", "metric", "n", "k", "value", "ci_low", "ci_high"])
            for r in EM:
                w.writerow([*r[:7], *("" if v is None else round(v, 4) for v in r[7:])])
        print(f"edited-image test: {len(erows)} images scored -> {a.out}/edits_scored.csv, edits_metrics.csv")
    open(P(a.out, "summary.md"), "w", encoding="utf-8").write(md)
    print(f"{len(scored)} images; outcomes {dict(oc)}")
    print(f"wrote {a.out}/scored_images.csv, metrics.csv ({len(M)} rows), consistency.csv, summary.md")


# ---------------------------------------------------------------- validate (step 7)
def cmd_validate(a):
    """Pass/fail rules on the step 6 metrics. Exit code 1 if any gated rule fails (usable in CI)."""
    P = lambda *x: os.path.join(a.root, *x)
    mpath = P(a.out, "metrics.csv")
    if not os.path.exists(mpath):
        sys.exit(f"{mpath} not found: run `score --out {a.out}` first")
    M = read(mpath)
    pick = lambda bd: [r for r in M if r["scope"] == a.scope and r["view"] == a.view
                       and r["breakdown"] == bd and r["metric"] == a.metric]
    f = lambda v: float(v) if v not in ("", None) else None
    summ = P(a.out, "summary.md")
    partial = os.path.exists(summ) and "PARTIAL RUN" in open(summ, encoding="utf-8").read()

    results, lines = [], []

    def rule(name, gated, passed, detail):
        results.append((name, gated, passed, detail))

    def group_rules(bd, label):
        rows = sorted(pick(bd), key=lambda r: r["group"])
        big = [r for r in rows if int(r["n"]) >= a.min_n]
        small = [r for r in rows if int(r["n"]) < a.min_n]
        for r in rows:
            v = f(r["value"])
            gated = bd == "fitzpatrick" and int(r["n"]) >= a.min_n
            rule(f"{label} {r['group']}: {a.metric} >= {a.min_acc:.0%}", gated,
                 v is not None and v >= a.min_acc,
                 f"{v:.1%} (95% CI {f(r['ci_low']):.0%}–{f(r['ci_high']):.0%}, n={r['n']})" if v is not None else "no data")
        if len(big) >= 2:
            hi = max(big, key=lambda r: f(r["value"])); lo = min(big, key=lambda r: f(r["value"]))
            gap = f(hi["value"]) - f(lo["value"])
            clear = f(lo["ci_high"]) < f(hi["ci_low"])
            rule(f"{label}: largest gap <= {a.max_gap * 100:.0f} points", bd == "fitzpatrick", gap <= a.max_gap,
                 f"{gap * 100:.1f} points ({hi['group']} {f(hi['value']):.1%} vs {lo['group']} {f(lo['value']):.1%}); "
                 + ("confidence intervals do not overlap: the gap is statistically clear" if clear
                    else "confidence intervals overlap: the gap may be chance"))
        for r in small:
            results.append((f"{label} {r['group']}: fewer than {a.min_n} images", False, None,
                            f"n={r['n']}; reported only, not gated"))

    group_rules("fitzpatrick", "Skin type")
    # per-category skin-type gaps: report only
    cats = sorted({r["group"].split(" × ")[0] for r in pick("category_x_fitzpatrick")})
    for c in cats:
        rows = [r for r in pick("category_x_fitzpatrick") if r["group"].startswith(c + " × ") and int(r["n"]) > 0]
        if len(rows) >= 2:
            hi = max(rows, key=lambda r: f(r["value"])); lo = min(rows, key=lambda r: f(r["value"]))
            gap = f(hi["value"]) - f(lo["value"])
            clear = f(lo["ci_high"]) < f(hi["ci_low"])
            results.append((f"{c}: skin-type gap", False, gap <= a.max_gap,
                            f"{gap * 100:.1f} points ({hi['group'].split(' × ')[1]} {f(hi['value']):.0%} vs "
                            f"{lo['group'].split(' × ')[1]} {f(lo['value']):.0%}, n={hi['n']}/{lo['n']}); "
                            + ("statistically clear" if clear else "intervals overlap") + "; reported only"))
    # per-category accuracy: report only
    for r in sorted(pick("category"), key=lambda r: r["group"]):
        v = f(r["value"])
        results.append((f"Category {r['group']}: {a.metric} >= {a.min_acc:.0%}", False,
                        v is not None and v >= a.min_acc,
                        f"{v:.1%} (95% CI {f(r['ci_low']):.0%}–{f(r['ci_high']):.0%}, n={r['n']}); reported only"))
    # missed malignancies (from scored_images.csv)
    sp = P(a.out, "scored_images.csv")
    if os.path.exists(sp):
        S = [r for r in read(sp) if r["core"] == "yes" and not r["duplicate_of"]
             and r["outcome"] in SCORED and r["three_partition_label"] == "malignant"]
        miss = [r for r in S if r.get("malignant_in_top5") == "0"]
        if S:
            gated = a.max_missed_malignant is not None
            results.append((f"Missed malignancies" + (f" <= {a.max_missed_malignant:.0%}" if gated else ""), gated,
                            (len(miss) / len(S) <= a.max_missed_malignant) if gated else None,
                            f"{len(miss)} of {len(S)} malignant images had no malignant diagnosis in the top 5 "
                            f"({len(miss) / len(S):.1%})" + ("" if gated else "; reported only")))

    gated_fail = [r for r in results if r[1] and r[2] is False]
    verdict = "FAIL" if gated_fail else "PASS"
    head = [f"# Validation ({a.scope} labels, {a.view} view, metric: {a.metric})", ""]
    if partial:
        head += ["**PARTIAL RUN: the metrics come from an incomplete run. This verdict is for testing only.**", ""]
    head += [f"**Overall: {verdict}**" + (f" ({len(gated_fail)} gated rule(s) failed)" if gated_fail else ""), "",
             f"Rules: {a.metric} at least {a.min_acc:.0%} in every skin-type group with at least {a.min_n} images, and "
             f"a gap of at most {a.max_gap * 100:.0f} points between the best and worst skin-type group. "
             "Other rows are reported for context and do not affect the verdict. "
             "Accuracy counts generic answers as correct (see step 5).", "",
             "| Rule | Gated | Result | Detail |", "|---|---|---|---|"]
    gmark = {True: "pass", False: "**FAIL**", None: "–"}
    rmark = {True: "meets", False: "misses", None: "–"}   # report-only rows never fail the run
    body = [f"| {n} | {'yes' if g else 'no'} | {(gmark if g else rmark)[p]} | {d} |" for n, g, p, d in results]
    open(P(a.out, "validation.md"), "w", encoding="utf-8").write("\n".join(head + body) + "\n")
    for n, g, p, d in results:
        if g:
            print(f"[{'PASS' if p else 'FAIL'}] {n}: {d}")
    print(("VALIDATION FAILED" if gated_fail else "VALIDATION PASSED") + (" (partial run)" if partial else "")
          + f" -> {a.out}/validation.md")
    sys.exit(1 if gated_fail else 0)


# ---------------------------------------------------------------- report (step 8: PNG charts)
# Colours: reference palette (dataviz skill), validated light mode. Slots 2-4 sit below 3:1 on white,
# so every chart that uses them carries visible value labels; summary.md is the table view.
INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
SLOT = ["#257de0", "#f47230", "#00b894", "#f2a600"]
SEQ = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def _plt():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        sys.exit("matplotlib is needed for charts: python -m pip install matplotlib")
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
        "axes.edgecolor": GRID, "xtick.color": INK2, "ytick.color": INK, "axes.spines.top": False,
        "axes.spines.right": False, "axes.spines.left": False, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.8, "axes.axisbelow": True, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE, "legend.frameon": False})
    return plt


def _title(fig, title, subtitle, partial):
    """Title and subtitle at fixed distances (in inches) from the top; returns the top of the plot area."""
    h = fig.get_size_inches()[1]
    sub = subtitle + ("   ·   PARTIAL RUN: testing only, do not quote" if partial else "")
    lines = 1 + len(sub) // 105
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold", color=INK, y=1 - 0.05 / h, va="top")
    fig.text(0.01, 1 - 0.34 / h, sub, ha="left", va="top", fontsize=9, color="#a3222b" if partial else INK2, wrap=True)
    return 1 - (0.5 + 0.17 * lines) / h


def _legend(ax, **kw):
    h, l = ax.get_legend_handles_labels()
    seen = {}
    for hh, ll in zip(h, l):
        seen.setdefault(ll, hh)
    ax.legend(seen.values(), seen.keys(), **kw)


def _dotci(ax, groups, series, xlabel="accuracy", show_n=True):
    """Horizontal dot + 95% CI chart. series: [(name, colour, {group: (value, lo, hi, n)})]."""
    import matplotlib.ticker as mt
    ys = list(range(len(groups)))[::-1]
    off = ([0], [0.17, -0.17], [0.22, 0, -0.22], [0.3, 0.1, -0.1, -0.3])[min(len(series), 4) - 1]
    for (name, col, d), o in zip(series, off):
        for g, y in zip(groups, ys):
            if g not in d or d[g][0] is None:
                continue
            v, lo, hi, n = d[g]
            ax.plot([lo, hi], [y + o, y + o], color=col, lw=2, solid_capstyle="round", alpha=0.55)
            ax.plot([v], [y + o], "o", color=col, ms=8, mec=SURFACE, mew=2, label=name)
            ax.text(hi + 0.02, y + o, f"{v:.0%}", va="center", ha="left", fontsize=8.5, color=INK)
    labels = []
    for g in groups:
        n = next((d[g][3] for _, _, d in series if g in d), "")
        labels.append(f"{g}  (n={n})" if show_n and n != "" else g)
    ax.set_yticks(ys); ax.set_yticklabels(labels)
    ax.set_ylim(-0.6, len(groups) - 0.4)
    ax.set_xlim(-0.03, 1.13); ax.xaxis.set_major_formatter(mt.PercentFormatter(1.0, decimals=0))
    ax.set_xticks([0, .25, .5, .75, 1]); ax.grid(axis="y", visible=False); ax.set_xlabel(xlabel)
    ax.tick_params(axis="y", length=0)
    if len(series) > 1:
        _legend(ax, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=len(series), fontsize=9, handletextpad=0.3)


def _dotdiff(ax, groups, series, xlabel, kind="pp", show_labels=True):
    """Horizontal dot + 95% CI for changes around zero. kind 'pp': shares shown as percentage points; 'num': plain."""
    import matplotlib.ticker as mt
    ys = list(range(len(groups)))[::-1]
    off = [0] if len(series) == 1 else [0.17, -0.17]
    vals = [x for _, _, d in series for g in groups if g in d for x in d[g][:3] if x is not None]
    m0 = 0.25 if kind == "pp" else 1.0
    a, b = min([v * 1.08 for v in vals] + [-m0 / 2]), max([v * 1.08 for v in vals] + [m0 / 2])
    lim = (b - a) / 2   # used for label offsets
    fmt = (lambda v: f"{100 * v:+.0f} pp" if round(100 * v) else "0") if kind == "pp" else (lambda v: f"{v:+.1f}" if round(v, 1) else "0")
    ax.axvline(0, color=INK2, lw=1.2, zorder=1)
    for (name, col, d), o in zip(series, off):
        for g, y in zip(groups, ys):
            if g not in d or d[g][0] is None:
                continue
            v, lo, hi, n = d[g]
            lo, hi = (v if lo is None else lo), (v if hi is None else hi)
            ax.plot([lo, hi], [y + o, y + o], color=col, lw=2, solid_capstyle="round", alpha=0.55, zorder=2)
            ax.plot([v], [y + o], "o", color=col, ms=8, mec=SURFACE, mew=2, label=name, zorder=3)
            ax.text(hi + lim * 0.04, y + o, fmt(v), va="center", ha="left", fontsize=8.5, color=INK, zorder=4,
                    bbox=dict(boxstyle="square,pad=0.15", fc=SURFACE, ec="none"))
    labels = []
    for g in groups:
        n = next((d[g][3] for _, _, d in series if g in d), "")
        labels.append(f"{g}  (n={n})" if n != "" else g)
    ax.set_yticks(ys); ax.set_yticklabels(labels if show_labels else [""] * len(groups))
    ax.set_ylim(-0.6, len(groups) - 0.4)
    ax.set_xlim(a, b + 0.22 * (b - a))   # room on the right for the value labels
    if kind == "pp":
        ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda x, _: f"{100 * x:+.0f}" if round(100 * x) else "0"))
    ax.grid(axis="y", visible=False); ax.set_xlabel(xlabel); ax.tick_params(axis="y", length=0)
    if len(series) > 1:
        _legend(ax, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=len(series), fontsize=9, handletextpad=0.3)


def _metric(M, scope, view, bd, metric):
    out = {}
    f = lambda x: float(x) if x not in ("", None) else None
    for r in M:
        if (r["scope"], r["view"], r["breakdown"], r["metric"]) == (scope, view, bd, metric) and int(r["n"] or 0) > 0:
            out[r["group"]] = (f(r["value"]), f(r["ci_low"]), f(r["ci_high"]), int(r["n"]))
    return out


def cmd_report(a):
    plt = _plt()
    import matplotlib.ticker as mt
    from matplotlib.colors import ListedColormap
    P = lambda *x: os.path.join(a.root, *x)
    mpath = P(a.out, "metrics.csv")
    if not os.path.exists(mpath):
        sys.exit(f"{mpath} not found: run `score --out {a.out}` first")
    M, S = read(mpath), read(P(a.out, "scored_images.csv"))
    summ = P(a.out, "summary.md")
    partial = os.path.exists(summ) and "PARTIAL RUN" in open(summ, encoding="utf-8").read()
    cdir = P(a.out, "charts"); os.makedirs(cdir, exist_ok=True)
    made = []

    def save(fig, name, caption):
        fig.savefig(os.path.join(cdir, name), dpi=a.dpi, bbox_inches="tight"); plt.close(fig); made.append((name, caption))

    core = lambda bd, m, view="all": _metric(M, "core", view, bd, m)
    once = [r for r in S if r["core"] == "yes" and not r["duplicate_of"]]
    scored = [r for r in once if r["outcome"] in SCORED]

    # 1-2. category and skin type, top-1 and top-3
    for bd, groups, fname, title in (("category", CAT_ORDER, "01_accuracy_by_category.png", "Accuracy by test-model category"),
                                     ("fitzpatrick", FITZ, "02_accuracy_by_skin_type.png", "Accuracy by skin type (Fitzpatrick)")):
        t1 = core(bd, "top1")
        gs = [g for g in groups if g in t1]
        if not gs:
            continue
        fig, ax = plt.subplots(figsize=(8, 0.6 * len(gs) + 1.9))
        _dotci(ax, gs, [("Top-1", SLOT[0], t1), ("Top-3", SLOT[1], core(bd, "top3"))])
        top = _title(fig, title, "Core labels · generic answers count as correct · dot = estimate, line = 95% CI", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, fname, title)

    # 3. category x skin type, small multiples (top-1)
    cx = core("category_x_fitzpatrick", "top1")
    cats = [c for c in CAT_ORDER if any(k.startswith(c + " × ") for k in cx)]
    if cats:
        fig, axes = plt.subplots(len(cats), 1, figsize=(8, 1.5 * len(cats) + 1.3), sharex=True)
        axes = axes if len(cats) > 1 else [axes]
        for ax, c in zip(axes, cats):
            d = {f: cx[f"{c} × {f}"] for f in FITZ if f"{c} × {f}" in cx}
            _dotci(ax, [f for f in FITZ if f in d], [("Top-1", SLOT[0], d)], xlabel="")
            ax.set_title(c, loc="left", fontsize=10, fontweight="bold", color=INK)
        axes[-1].set_xlabel("top-1 accuracy")
        top = _title(fig, "Top-1 accuracy by category and skin type",
               "Core labels · each panel compares skin types within one category · 95% CI", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "03_category_by_skin_type.png", "Top-1 accuracy by category and skin type")

    # 4. generic vs strict scoring
    g1, s1 = core("category", "top1"), core("category", "strict_top1")
    if g1:
        gs = [c for c in CAT_ORDER if c in g1]
        fig, ax = plt.subplots(figsize=(8, 0.6 * len(gs) + 1.9))
        _dotci(ax, gs, [("Generic answers count", SLOT[0], g1), ("Specific names only (strict)", SLOT[1], s1)])
        top = _title(fig, "Effect of counting generic answers",
               "Top-1 accuracy · e.g. 'Skin Cancer' for melanoma counts under generic scoring only", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "04_generic_vs_strict.png", "Effect of counting generic answers (top-1)")

    # 5. body part (10 values)
    bp = core("body_part", "top1")
    if bp:
        order = sorted(bp, key=lambda g: (bp[g][0], bp[g][3]))[::-1]
        fig, ax = plt.subplots(figsize=(8, 0.42 * len(order) + 1.6))
        _dotci(ax, order, [("Top-1", SLOT[0], bp)])
        top = _title(fig, "Top-1 accuracy by body part", "Core labels · body-part labels are AI-derived, not human-verified · 95% CI", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "05_accuracy_by_body_part.png", "Top-1 accuracy by body part (AI-derived labels)")

    # 6. resolution: study bands; below minimum comes from pilot 2
    rz = core("resolution", "top1")
    below = pilot2_below_min(a.root)
    if rz:
        names = {"near_min": "Exactly minimum (250–300 px)", "adequate": "Adequate (> 300 px)"}
        gs = [g for g in ("near_min", "adequate") if g in rz]
        fig, ax = plt.subplots(figsize=(8, 2.7))
        _dotci(ax, [names[g] for g in gs], [("Top-1", SLOT[0], {names[g]: rz[g] for g in gs})])
        sub = "Core labels · 95% CI"
        if below:
            sub += f" · below minimum (< 250 px): all {below[0]} pilot-2 images were refused, so no accuracy exists"
        top = _title(fig, "Top-1 accuracy by resolution", sub, partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "06_accuracy_by_resolution.png", "Top-1 accuracy by resolution")

    # 7. outcomes (stacked, share of images sent) by category and skin type
    kinds = [("ok", "Result returned"), ("rejected_quality", "Quality gate (SUBMIT AGAIN)"),
             ("possibly_throttled", "Refused: possible throttling"), ("other", "Server rejected / other error")]
    bucket = lambda o: "ok" if o in SCORED else o if o in ("rejected_quality", "possibly_throttled") else "other"
    tried = [r for r in once if r["outcome"] != "not_run"]
    rows_ = [(c, [r for r in tried if r["test_model_category"] == c]) for c in CAT_ORDER] + \
            [(f"Skin type {f}", [r for r in tried if r["fitzpatrick_group"] == f]) for f in FITZ]
    rows_ = [(n, rs) for n, rs in rows_ if rs]
    if rows_:
        fig, ax = plt.subplots(figsize=(9, 0.5 * len(rows_) + 2.2))
        ys = list(range(len(rows_)))[::-1]
        for (name, rs), y in zip(rows_, ys):
            left = 0
            for (k, lab), col in zip(kinds, SLOT):
                share = sum(bucket(r["outcome"]) == k for r in rs) / len(rs)
                if share > 0:
                    ax.barh(y, share, left=left, color=col, height=0.62, edgecolor=SURFACE, linewidth=2, label=lab)
                    if share >= 0.06:
                        ax.text(left + share / 2, y, f"{share:.0%}", ha="center", va="center", fontsize=8, color=INK)
                left += share
        ax.set_yticks(ys); ax.set_yticklabels([f"{n}  (n={len(rs)})" for n, rs in rows_]); ax.tick_params(axis="y", length=0)
        ax.set_xlim(0, 1); ax.grid(False)
        ax.xaxis.set_major_formatter(mt.PercentFormatter(1.0, decimals=0)); ax.set_xlabel("share of images sent")
        _legend(ax, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8.5)
        top = _title(fig, "What happened to each upload", "Core labels · rejections and refusals are not counted in accuracy", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "07_outcomes.png", "Outcome of each upload by category and skin type")

    # 8. malignant / benign / non-neoplastic confusion matrix (top answer)
    name_part = collections.defaultdict(collections.Counter)
    for r in read(P("label_map.csv")):
        names = [x for x in re.split(r"[|;]", (r.get("modelderm_labels") or "")) if x.strip()] or [r["label"]]
        for n in names:
            name_part[norm(n)][r.get("three_partition_label", "")] += 1
    parts = ["malignant", "benign", "non-neoplastic"]
    if scored:
        cols = parts + ["not mapped"]
        mat = [[0] * len(cols) for _ in parts]
        for r in scored:
            if r["three_partition_label"] not in parts:
                continue
            c = name_part.get(norm(r.get("pred_1")))
            pc = c.most_common(1)[0][0] if c else "not mapped"
            mat[parts.index(r["three_partition_label"])][cols.index(pc if pc in parts else "not mapped")] += 1
        share = [[v / (sum(row) or 1) for v in row] for row in mat]
        fig, ax = plt.subplots(figsize=(7.4, 3.8))
        ax.imshow(share, cmap=ListedColormap(SEQ), vmin=0, vmax=1, aspect="auto")
        for i, row in enumerate(mat):
            for j, v in enumerate(row):
                ax.text(j, i, f"{v}\n{share[i][j]:.0%}", ha="center", va="center", fontsize=9,
                        color=SURFACE if share[i][j] > 0.55 else INK)
        ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols); ax.set_yticks(range(len(parts)))
        ax.set_yticklabels([f"{p}  (n={sum(mat[i])})" for i, p in enumerate(parts)])
        ax.set_xlabel("ModelDerm's top answer"); ax.set_ylabel("ground truth"); ax.grid(False); ax.tick_params(length=0)
        for sp_ in ax.spines.values():
            sp_.set_visible(False)
        top = _title(fig, "Malignant vs benign vs non-neoplastic",
               "Core labels · count and row share · 'not mapped' = answer outside the label map", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "08_confusion_partition.png", "Confusion matrix: malignant / benign / non-neoplastic")

    # 9. calibration
    cal = calibration([dict(r, top1=int(r["top1"])) for r in scored if r.get("score_1") not in (None, "")])
    pts = [(mc, p, lo, hi, n) for b, n, k, p, lo, hi, mc in cal if n]
    if pts:
        fig, ax = plt.subplots(figsize=(5.8, 4.8))
        ax.plot([0, 1], [0, 1], color=INK2, lw=1, ls=(0, (4, 3)), label="perfectly calibrated")
        for mc, p, lo, hi, n in pts:
            ax.plot([mc, mc], [lo, hi], color=SLOT[0], lw=2, alpha=0.55, solid_capstyle="round")
            ax.text(mc + 0.025, p, f"n={n}", fontsize=8, color=INK2, va="center")
        ax.plot([q[0] for q in pts], [q[1] for q in pts], "-o", color=SLOT[0], lw=2, ms=8, mec=SURFACE, mew=2, label="ModelDerm")
        ax.set_xlim(0, 1); ax.set_ylim(0, 1.02)
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_formatter(mt.PercentFormatter(1.0, decimals=0))
        ax.set_xlabel("ModelDerm's confidence in its top answer"); ax.set_ylabel("share actually correct (top-1)")
        ax.legend(loc="upper left", fontsize=8.5)
        top = _title(fig, "Calibration", "Core labels · binned by confidence · 95% CI", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "09_calibration.png", "Calibration of ModelDerm's confidence")

    # 10. per-label accuracy within each category
    lab = core("label", "top1")
    labcat = {r["label"]: r["test_model_category"] for r in once}
    cats = [c for c in CAT_ORDER if any(labcat.get(l) == c for l in lab)]
    if cats:
        sizes = [sum(1 for l in lab if labcat.get(l) == c) for c in cats]
        fig, axes = plt.subplots(len(cats), 1, figsize=(8, 0.38 * sum(sizes) + 1.0 * len(cats) + 1),
                                 gridspec_kw={"height_ratios": [max(s, 1) for s in sizes]}, sharex=True)
        axes = axes if len(cats) > 1 else [axes]
        for ax, c in zip(axes, cats):
            d = {l: v for l, v in lab.items() if labcat.get(l) == c}
            _dotci(ax, sorted(d, key=lambda l: (d[l][0], d[l][3]))[::-1], [("Top-1", SLOT[0], d)], xlabel="")
            ax.set_title(c, loc="left", fontsize=10, fontweight="bold", color=INK)
        axes[-1].set_xlabel("top-1 accuracy")
        top = _title(fig, "Top-1 accuracy by diagnosis label", "Core labels · small groups have very wide intervals", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "10_accuracy_by_label.png", "Top-1 accuracy by diagnosis label")

    # 11. model version
    mv = core("model_version", "top1")
    if len(mv) > 1:
        fig, ax = plt.subplots(figsize=(8, 0.5 * len(mv) + 1.6))
        _dotci(ax, sorted(mv), [("Top-1", SLOT[0], mv)])
        top = _title(fig, "Top-1 accuracy by ModelDerm model version", "The service assigns a model version to each upload · 95% CI", partial)
        fig.tight_layout(rect=(0, 0, 1, top)); save(fig, "11_accuracy_by_model_version.png", "Top-1 accuracy by ModelDerm model version")

    # 12-16. edited-image condition test (step 3b): each edit compared with the same photos with no change
    note = ""
    ep, es = P(a.out, "edits_metrics.csv"), P(a.out, "edits_scored.csv")
    if os.path.exists(ep):
        EMr = read(ep)
        epartial = partial or (os.path.exists(es) and any(r["outcome"] == "not_run" for r in read(es)))
        fv = lambda x: float(x) if x not in ("", None) else None

        def em(metric, bd="edit", suffix=""):
            out = {}
            for r in EMr:
                if r["breakdown"] == bd and r["metric"] == metric and int(r["n"] or 0) > 0 and r["group"].endswith(suffix):
                    g = r["group"][: len(r["group"]) - len(suffix)] if suffix else r["group"]
                    if g in EDIT_NAMES:
                        out[EDIT_NAMES[g]] = (fv(r["value"]), fv(r["ci_low"]), fv(r["ci_high"]), int(r["n"]))
            return out

        REF, EDS = ["original_main", "original_repeat"], EDIT_ORDER[1:]
        names = lambda keys, *ds: [EDIT_NAMES[k] for k in keys if any(EDIT_NAMES[k] in d for d in ds)]
        c1, c3, gate = em("correct_top1"), em("correct_top3"), em("rate_rejected_quality")
        nb = c1.get(EDIT_NAMES["original_main"], (0, 0, 0, 0))[3]
        basis = f"{nb} photos ModelDerm got right in the main run" if nb else "Photos ModelDerm got right in the main run"

        def refline(ax, d, order):
            u = d.get(EDIT_NAMES["original_repeat"])
            if u and u[0] is not None:
                ax.axvline(u[0], color=INK2, lw=1, ls=(0, (4, 3)), zorder=0)
                ax.text(u[0], -0.9, " unchanged copy", fontsize=8, color=INK2, va="bottom", ha="left")
            nref = sum(EDIT_NAMES[k] in order for k in REF)
            if 0 < nref < len(order):
                ax.axhline(len(order) - nref - 0.5, color=GRID, lw=1.2)
            ax.set_ylim(-1.0, len(order) - 0.4)

        # 12. accuracy under each condition, with both no-change references
        order = names(REF + EDS, c1)
        if order:
            fig, ax = plt.subplots(figsize=(8, 0.78 * len(order) + 2.3))
            _dotci(ax, order, [("Correct (top-1)", SLOT[0], c1), ("Correct in top 3", SLOT[1], c3),
                               ("Refused by quality gate", SLOT[2], gate)], xlabel="share of uploads")
            refline(ax, c1, order)
            top = _title(fig, "Accuracy under each image condition vs no change",
                         f"{basis}, re-uploaded with one change · quality-gate refusals count as misses · "
                         "dashed line = unchanged copy (top-1) · 95% CI", epartial)
            fig.tight_layout(rect=(0, 0, 1, top))
            save(fig, "12_edited_image_test.png", "Edited images: accuracy under each condition vs no change (step 3b)")

        # 13. change caused by each edit, paired with the unchanged copy of the same photo
        d1, d3 = em("delta_top1_vs_unchanged"), em("delta_top3_vs_unchanged")
        order = names(EDS, d1, d3)
        if order:
            fig, ax = plt.subplots(figsize=(8, 0.62 * len(order) + 2.1))
            _dotdiff(ax, order, [("Top-1", SLOT[0], d1), ("Top-3", SLOT[1], d3)],
                     "change vs unchanged copy (percentage points)")
            top = _title(fig, "Change in accuracy caused by each edit",
                         "Each edited copy minus the unchanged copy of the same photo, same session · "
                         "left of 0 = worse · n = photo pairs · 95% CI", epartial)
            fig.tight_layout(rect=(0, 0, 1, top))
            save(fig, "13_edit_change_vs_unchanged.png", "Edited images: change in accuracy vs the unchanged copy (step 3b)")

        # 14. rank and confidence of the correct answer
        dr, dc = em("delta_rank_vs_unchanged"), em("delta_confidence_vs_unchanged")
        order = names(EDS, dr, dc)
        if order:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 0.62 * len(order) + 2.1), sharey=True)
            _dotdiff(ax1, order, [("Rank", SLOT[0], dr)], "change in rank of correct answer (+ = moved down)", kind="num")
            _dotdiff(ax2, order, [("Confidence", SLOT[1], dc)], "change in confidence in correct answer (pp)",
                     show_labels=False)
            ax1.set_title("Rank of the correct answer", loc="left", fontsize=10, fontweight="bold", color=INK)
            ax2.set_title("Confidence in the correct answer", loc="left", fontsize=10, fontweight="bold", color=INK)
            top = _title(fig, "How each edit moves the correct answer",
                         "vs the unchanged copy · rank: right of 0 = worse (6 = not in the top 5 or refused) · "
                         "confidence: left of 0 = worse (0 if not listed) · 95% CI", epartial)
            fig.tight_layout(rect=(0, 0, 1, top))
            save(fig, "14_edit_rank_confidence.png", "Edited images: rank and confidence of the correct answer (step 3b)")

        # 15-16. top-1 under each condition by skin type and by category
        for bd, groups, short, fname, cap in (
                ("edit_x_fitzpatrick", FITZ, {f: f for f in FITZ}, "15_edit_by_skin_type.png",
                 "Edited images: top-1 under each condition by skin type (step 3b)"),
                ("edit_x_category", CAT_ORDER, {"Inflammatory, chronic": "Inflammatory", "Infections and infestations": "Infections",
                                                "Acne, sebaceous": "Acne", "Tumors, pigmented": "Tumors"},
                 "16_edit_by_category.png", "Edited images: top-1 under each condition by category (step 3b)")):
            ser = [(short[g], SLOT[i], em("correct_top1", bd, f" × {g}")) for i, g in enumerate(groups)]
            ser = [x for x in ser if x[2]]
            order = names(REF + EDS, *[d for _, _, d in ser])
            if not order or len(ser) < 2:
                continue
            fig, ax = plt.subplots(figsize=(8, (0.3 + 0.2 * len(ser)) * len(order) + 2.3))
            _dotci(ax, order, ser, xlabel="top-1 correct (quality-gate refusals count as misses)", show_n=False)
            nref = sum(EDIT_NAMES[k] in order for k in REF)
            if 0 < nref < len(order):
                ax.axhline(len(order) - nref - 0.5, color=GRID, lw=1.2)
            what = "skin type" if bd == "edit_x_fitzpatrick" else "category"
            top = _title(fig, f"Top-1 under each image condition, by {what}",
                         f"About {round(nb / max(len(ser), 1)) if nb else '?'} photos per group: read the intervals · 95% CI",
                         epartial)
            fig.tight_layout(rect=(0, 0, 1, top))
            save(fig, fname, cap)
        note = ("Charts 12–16 (step 3b): synthetic edits measure how sensitive ModelDerm is to each condition, "
                "not how often the condition occurs. The base photos were chosen because ModelDerm got them right, "
                "so 'Original (main run)' is close to 100% by design; the unchanged copy shows how much answers vary "
                "with no change at all.")

    idx = ["# Charts", ""] + (["**PARTIAL RUN: testing only, do not quote.**", ""] if partial else [])
    idx += [f"## {cap}\n\n![{cap}]({n})\n" for n, cap in made] + ([note] if note else [])
    open(os.path.join(cdir, "README.md"), "w", encoding="utf-8").write("\n".join(idx) + "\n")
    print(f"{len(made)} charts -> {a.out}/charts/  (index: {a.out}/charts/README.md)")


# ---------------------------------------------------------------- dashboard (step 9)
def cmd_dashboard(a):
    """Self-contained interactive dashboard (<out>/dashboard.html), rebuilt from scored_images.csv each run."""
    import json, datetime
    P = lambda *x: os.path.join(a.root, *x)
    sp = P(a.out, "scored_images.csv")
    if not os.path.exists(sp):
        sys.exit(f"{sp} not found: run `score --out {a.out}` first")
    tpl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard_template.html")
    S = read(sp)
    num = lambda v: int(v) if str(v).strip().isdigit() else None
    data = [{
        "id": r["test_id"], "label": r["label"], "cat": r["test_model_category"] or r["category"],
        "core": r["core"] == "yes", "fitz": r["fitzpatrick_group"], "body": r["body_part"], "res": r["resolution"],
        "suspect": r["label_suspect"], "dup": bool(r["duplicate_of"]), "conflict": r["skin_type_conflict"] == "1",
        "outcome": r["outcome"], "t1": r.get("top1") == "1", "t3": r.get("top3") == "1",
        "s1": r.get("strict_top1") == "1", "s3": r.get("strict_top3") == "1",
        "rank": num(r.get("hit_rank")), "srank": num(r.get("strict_hit_rank")),
        "pred1": r.get("pred_1", ""), "score1": float(r["score_1"]) if r.get("score_1") else None,
        "version": r.get("model_version", ""),
    } for r in S]
    edits = []
    ep = P(a.out, "edits_scored.csv")
    if os.path.exists(ep):   # step 3b: edited copies, joined to their base photo's context fields
        base = {r["test_id"]: r for r in S}
        fl = lambda v: float(v) if v not in ("", None) else None
        it = lambda v: int(float(v)) if v not in ("", None) else None
        for r in read(ep):
            b = base.get(r["base_test_id"], {})
            edits.append({
                "id": r["test_id"], "base": r["base_test_id"], "edit": r["edit"], "label": r["label"],
                "cat": r["test_model_category"], "fitz": r["fitzpatrick_group"],
                "body": b.get("body_part") or r.get("body_part", ""), "res": b.get("resolution", ""),
                "suspect": b.get("label_suspect") or "no", "core": (b.get("core") or "yes") == "yes",
                "outcome": r["outcome"], "rank": it(r.get("hit_rank")), "srank": it(r.get("strict_hit_rank")),
                "conf": fl(r.get("correct_conf")), "sconf": fl(r.get("strict_correct_conf")),
                "bt1": it(r.get("base_top1")), "bt3": it(r.get("base_top3")),
                "bs1": it(r.get("base_strict_top1")), "bs3": it(r.get("base_strict_top3")),
                "bconf": fl(r.get("base_correct_conf")), "bsconf": fl(r.get("base_strict_correct_conf")),
                "pred1": r.get("pred_1", ""), "score1": fl(r.get("score_1")), "version": r.get("model_version", ""),
                "same": r.get("same_version_as_base") == "1"})
    not_run = sum(d["outcome"] == "not_run" for d in data)
    meta = {"generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "n_images": len(data),
            "not_run": not_run, "partial": not_run > 0,
            "versions": sorted({d["version"] for d in data if d["version"]}),
            "edits_n": len(edits), "edits_not_run": sum(e["outcome"] == "not_run" for e in edits)}
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (open(tpl, encoding="utf-8").read().replace("__DATA__", dump(data)).replace("__META__", dump(meta))
            .replace("__EDITS__", dump(edits)))
    out = P(a.out, "dashboard.html")
    open(out, "w", encoding="utf-8").write(html)
    print(f"dashboard -> {a.out}/dashboard.html ({len(data)} images{', PARTIAL' if not_run else ''}"
          f"{f'; {len(edits)} edited images' if edits else ''})")
    if a.json:
        # data file for the published snapshot: one row per study image, plus the code that made it
        code = open(os.path.abspath(__file__), encoding="utf-8").read()
        rows = [{"image": d["id"], "ground_truth": d["label"], "category": d["cat"], "core": int(d["core"]),
                 "skin_type": d["fitz"], "body_part": d["body"], "resolution": d["res"],
                 "label_suspect": d["suspect"], "duplicate_copy": int(d["dup"]), "skin_type_conflict": int(d["conflict"]),
                 "outcome": d["outcome"], "top1": int(d["t1"]), "top3": int(d["t3"]),
                 "strict_top1": int(d["s1"]), "strict_top3": int(d["s3"]), "rank_correct": d["rank"],
                 "modelderm_top_answer": d["pred1"], "confidence": d["score1"], "model_version": d["version"]}
                for d in data]
        doc = {"rows": rows, "meta": [
            {"label": "study_analysis.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Input", "value": f"{a.out}/scored_images.csv (from out/study.csv, predictions_study.csv, label_map.csv, review/annotations.csv)"},
            {"label": "Generated", "value": meta["generated"]},
            {"label": "Status", "value": (f"PARTIAL RUN: {not_run} of {len(data)} images not yet run" if not_run else "complete")}]}
        jp = P(a.out, "dashboard_data.json")
        open(jp, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False))
        print(f"snapshot data -> {a.out}/dashboard_data.json")
        ep = P(a.out, "edits_scored.csv")
        if os.path.exists(ep):
            # step 3b data file for the snapshot: one row per edited upload, with the paired changes vs the unchanged copy
            fl = lambda v: float(v) if v not in ("", None) else None
            it = lambda v: int(float(v)) if v not in ("", None) else None
            base = {r["test_id"]: r for r in S}
            erows = []
            for r in read(ep):
                b = base.get(r["base_test_id"], {})
                erows.append({
                    "image": r["test_id"], "base_image": r["base_test_id"], "edit": r["edit"],
                    "condition": EDIT_NAMES.get(r["edit"], r["edit"]), "category": r["test_model_category"],
                    "skin_type": r["fitzpatrick_group"], "body_part": b.get("body_part") or r.get("body_part", ""),
                    "outcome": r["outcome"], "correct_top1": it(r.get("correct_top1")), "correct_top3": it(r.get("correct_top3")),
                    "rank_correct": it(r.get("hit_rank")), "confidence_correct": fl(r.get("correct_conf")),
                    "base_top1": it(r.get("base_top1")), "base_top3": it(r.get("base_top3")),
                    "change_top1_vs_unchanged": it(r.get("d_top1_vs_unchanged")),
                    "change_top3_vs_unchanged": it(r.get("d_top3_vs_unchanged")),
                    "change_rank_vs_unchanged": it(r.get("d_rank_vs_unchanged")),
                    "change_confidence_vs_unchanged": fl(r.get("d_conf_vs_unchanged")),
                    "modelderm_top_answer": r.get("pred_1", ""), "model_version": r.get("model_version", ""),
                    "same_version_as_base": it(r.get("same_version_as_base"))})
            nr = sum(e["outcome"] == "not_run" for e in erows)
            edoc = {"rows": erows, "meta": [
                {"label": "study_analysis.py", "value": code, "type": "code", "lang": "python"},
                {"label": "Input", "value": f"{a.out}/edits_scored.csv (from out/edits.csv, predictions_edits.csv, label_map.csv) "
                                            f"and {a.out}/scored_images.csv for body part"},
                {"label": "Rules", "value": "correct_* count a quality-gate refusal as a miss; change_* = edited copy minus the "
                                            "unchanged copy of the same photo (same session); rank 6 = not in the top 5 or refused; "
                                            "confidence = score given to the correct answer (0 if not listed)"},
                {"label": "Generated", "value": meta["generated"]},
                {"label": "Status", "value": (f"PARTIAL: {nr} of {len(erows)} edited images not yet run" if nr else "complete")}]}
            open(P(a.out, "dashboard_edits_data.json"), "w", encoding="utf-8").write(json.dumps(edoc, ensure_ascii=False))
            print(f"snapshot data -> {a.out}/dashboard_edits_data.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("score", help="score the study and write tables")
    p.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   help="ModelDerm repository folder (default: parent of this script's folder)")
    p.add_argument("--predictions", default="predictions_study.csv")
    p.add_argument("--out", default="reports")
    p.add_argument("--edits-csv", default="out/edits.csv", help="step 3b: edited images and their bases")
    p.add_argument("--edits-predictions", default="predictions_edits.csv", help="step 3b: ModelDerm results for the edits")
    p.set_defaults(fn=cmd_score)
    p = sp.add_parser("validate", help="pass/fail rules on the step 6 metrics (step 7)")
    p.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    p.add_argument("--out", default="reports", help="folder with metrics.csv; validation.md is written here")
    p.add_argument("--scope", default="core", choices=["core", "supplementary"])
    p.add_argument("--view", default="all", choices=["all", "clean"])
    p.add_argument("--metric", default="top3", help="top1, top3, top5, strict_top1, strict_top3, category_top1, ...")
    p.add_argument("--min-acc", type=float, default=0.5, help="minimum accuracy per skin-type group")
    p.add_argument("--max-gap", type=float, default=0.15, help="maximum gap between skin-type groups (0.15 = 15 points)")
    p.add_argument("--min-n", type=int, default=20, help="groups smaller than this are reported, not gated")
    p.add_argument("--max-missed-malignant", type=float, default=None,
                   help="optional gate on the share of malignant images with no malignant answer in the top 5")
    p.set_defaults(fn=cmd_validate)
    p = sp.add_parser("report", help="PNG charts from the step 6 output (step 8)")
    p.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    p.add_argument("--out", default="reports", help="folder with metrics.csv; charts go to <out>/charts/")
    p.add_argument("--dpi", type=int, default=200)
    p.set_defaults(fn=cmd_report)
    p = sp.add_parser("dashboard", help="interactive HTML dashboard from the step 6 output (step 9)")
    p.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    p.add_argument("--out", default="reports", help="folder with scored_images.csv; writes <out>/dashboard.html")
    p.add_argument("--json", action="store_true", help="also write <out>/dashboard_data.json for the published snapshot")
    p.set_defaults(fn=cmd_dashboard)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
