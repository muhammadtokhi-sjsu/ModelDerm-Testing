#!/usr/bin/env python3
"""
Fitzpatrick17k -> ModelDerm test-set builder.

Subcommands
  prepare   Clean the CSV, add derived context columns (body-site hint, Fitzpatrick
            consensus, QC tier), write manifest.csv + label_map_template.csv
  resolve-dermaamin  Map dead DermaAmin URLs to the site's new WordPress image URLs
  download  Fetch images (or link an existing image archive) into images/<md5hash>.jpg
  sample    Draw a stratified test subset (e.g. N per label x Fitzpatrick group)
  score     Join ModelDerm predictions to ground truth and report accuracy by any
            context column (fitzpatrick, body_site, nine_partition_label, ...)

Usage
  python f17k_testset.py prepare  fitzpatrick17k.csv  out/
  python f17k_testset.py resolve-dermaamin out/manifest.csv
  python f17k_testset.py download out/manifest.csv    out/images [--archive DIR] [--source ...]
  python f17k_testset.py sample   out/manifest.csv    out/test_set.csv --per-cell 5
  python f17k_testset.py score    out/test_set.csv    predictions.csv label_map.csv \
                                  --by fitzpatrick_group body_site three_partition_label
Only the standard library is required (pandas is not needed).
"""
import argparse, csv, collections, json, os, random, re, shutil, sys, time, urllib.parse, urllib.request

# ---------------------------------------------------------------- body-site hints
# The CSV has NO anatomical-site column. Source URLs/filenames sometimes encode it
# (e.g. ".../psoriasis-scalp/psoriasis-scalp20.jpg"). These hints are inferred,
# incomplete, and must be treated as weak metadata; blank = unknown.
SITE_RULES = [
    ("scalp",        r"scalp|capiti|couro.?cabeludo"),
    ("face",         r"face|facial|faci|perioral|periorbital|eyelid|palpebra|nose|nasal|cheek|\blips?\b|labial|\bears?\b|auricul|forehead"),
    ("oral_mucosa",  r"oral|mouth|tongue|lingua|gingiv|buccal|mucos"),
    ("neck",         r"neck|cervical|pescoco"),
    ("trunk",        r"trunk|back|chest|abdom|torso|tronco|umbilic"),
    ("genital_perianal", r"genital|penile|penis|vulva|scrot|perianal|\banal\b|groin|inguinal"),
    ("hand_palm",    r"\bhands?\b|palm|finger|digit|dorsum.?hand|maos|palmar"),
    ("foot_sole",    r"foot|feet|sole|plantar|\btoes?\b|heel|\bpes\b"),
    ("nail",         r"nail|ungu|onych|paronych"),
    ("arm",          r"\barm\b|forearm|elbow|axilla|upper.?limb"),
    ("leg",          r"\bleg\b|shin|knee|thigh|lower.?limb|pretibial|ankle|calf"),
    ("flexural",     r"intertrig|flexur|axill"),
    ("generalized",  r"generali[sz]ed|widespread|disseminat|universal"),
]
SITE_RE = [(name, re.compile(rx, re.I)) for name, rx in SITE_RULES]

QC_TIERS = {  # dermatologist review of a ~500-image subset (Groh et al. 2021)
    "1": "diagnostic", "2": "characteristic", "3": "wrongly_labelled",
    "4": "other", "5": "potentially",
}


def infer_site(url):
    path = (url or "").split("/clinical-pic/")[-1].split("?")[0]
    path = re.sub(r"[_\-.]+", " ", path)
    hits = [name for name, rx in SITE_RE if rx.search(path)]
    return "|".join(dict.fromkeys(hits))


def fitz_group(v):
    return {1: "I-II", 2: "I-II", 3: "III-IV", 4: "III-IV", 5: "V-VI", 6: "V-VI"}.get(v, "unknown")


def to_int(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return -1


# ---------------------------------------------------------------- prepare
def cmd_prepare(a):
    os.makedirs(a.out, exist_ok=True)
    with open(a.csv, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    seen, out = set(), []
    for r in rows:
        h = r["md5hash"].strip()
        if not h or h in seen:
            continue
        seen.add(h)
        s, c = to_int(r["fitzpatrick_scale"]), to_int(r["fitzpatrick_centaur"])
        known = [v for v in (s, c) if 1 <= v <= 6]
        if s >= 1 and c >= 1:
            agree = "exact" if s == c else ("within1" if abs(s - c) == 1 else "disagree")
        else:
            agree = "single_rater" if known else "none"
        # consensus: exact match, else the one known rating, else rounded mean if within 1
        if agree == "exact" or agree == "single_rater":
            cons = known[0]
        elif agree == "within1":
            cons = max(s, c)  # conservative toward darker; change if you prefer
        else:
            cons = -1
        qc_raw = (r.get("qc") or "").strip()
        qc_tier = QC_TIERS.get(qc_raw[:1], "unreviewed") if qc_raw else "unreviewed"
        site = infer_site(r.get("url"))
        out.append({
            "md5hash": h,
            "image_file": f"{h}.jpg",
            "label": r["label"].strip(),
            "nine_partition_label": r["nine_partition_label"].strip(),
            "three_partition_label": r["three_partition_label"].strip(),
            "fitzpatrick_scale": s,
            "fitzpatrick_centaur": c,
            "fitzpatrick_consensus": cons,
            "fitzpatrick_agreement": agree,
            "fitzpatrick_group": fitz_group(cons),
            "qc": qc_raw,
            "qc_tier": qc_tier,
            "body_site": site or "unknown",
            "body_site_source": "url_inferred" if site else "",
            "source": "dermaamin" if "dermaamin" in (r.get("url") or "") else
                      ("atlasdermatologico" if "atlasderm" in (r.get("url") or "") else "unknown"),
            "url": (r.get("url") or "").strip(),
            "url_alphanum": (r.get("url_alphanum") or "").strip(),
        })
    cols = list(out[0].keys())
    with open(os.path.join(a.out, "manifest.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(out)

    # label-map template: you fill modelderm_label(s) with ModelDerm's own class names
    labels = collections.Counter((r["label"], r["nine_partition_label"], r["three_partition_label"]) for r in out)
    with open(os.path.join(a.out, "label_map_template.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["label", "nine_partition_label", "three_partition_label", "n_images",
                    "modelderm_labels", "notes"])
        for (lab, nine, three), n in sorted(labels.items()):
            w.writerow([lab, nine, three, n, "", ""])

    print(f"{len(rows)} rows -> {len(out)} unique images")
    for col in ("fitzpatrick_group", "fitzpatrick_agreement", "qc_tier", "body_site", "source"):
        cnt = collections.Counter(r[col] for r in out)
        top = ", ".join(f"{k}={v}" for k, v in cnt.most_common(8))
        print(f"  {col}: {top}")


# ---------------------------------------------------------------- resolve-dermaamin
# DermaAmin moved to WordPress. Old: /site/images/clinical-pic/p/psoriasis-scalp/psoriasis-scalp20.jpg
# New: /wp-content/uploads/<YYYY>/<MM>/psoriasis-scalp20.jpg  (month varies per upload, and
# WordPress appends -1, -2 ... on filename clashes). The media REST API lists every upload,
# so we page through it once (~100 per request) and match on filename.
MEDIA_API = ("https://dermaamin.com/wp-json/wp/v2/media?per_page=100&page={}&orderby=id&order=asc"
             "&_fields=source_url,media_details.width,media_details.height")
SUFFIX_RE = re.compile(r"^(.*?)(?:-\d+)?$")


def fetch_media_index(cache, delay):
    """Page through the media API. Progress is saved after every page, so an
    interrupted run (Ctrl+C, network drop) resumes where it stopped."""
    partial = cache + ".partial"
    if os.path.exists(cache):
        return json.load(open(cache, encoding="utf-8"))
    state = json.load(open(partial, encoding="utf-8")) if os.path.exists(partial) else {"page": 0, "items": []}
    items, page, total = state["items"], state["page"] + 1, "?"
    if state["page"]:
        print(f"  resuming at page {page} ({len(items)} items cached)")
    while True:
        req = urllib.request.Request(MEDIA_API.format(page), headers={"User-Agent": "research-testset/1.0"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    total = resp.headers.get("X-WP-TotalPages", total)
                    batch = json.loads(resp.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code == 400:      # WordPress: page number past the end
                    batch = []; break
                if attempt == 2: raise
            except (urllib.error.URLError, TimeoutError, ValueError):
                if attempt == 2: raise
            time.sleep(5 * (attempt + 1))
        if not batch:
            break
        for m in batch:
            md = m.get("media_details") or {}
            items.append({"url": m["source_url"], "w": md.get("width"), "h": md.get("height")})
        json.dump({"page": page, "items": items}, open(partial, "w", encoding="utf-8"))
        print(f"  media page {page}/{total}: {len(items)} items", flush=True)
        if str(page) == str(total):
            break
        page += 1
        time.sleep(delay)
    json.dump(items, open(cache, "w", encoding="utf-8"))
    if os.path.exists(partial):
        os.replace(partial, partial + ".done")   # keep, harmless; avoids needing delete rights
    return items


def stem(url):
    name = urllib.parse.unquote(url.rsplit("/", 1)[-1]).lower()
    return os.path.splitext(name)[0]


def build_lookup(items):
    exact, loose = collections.defaultdict(list), collections.defaultdict(list)
    for it in items:
        st = stem(it["url"])
        exact[st].append(it)
        loose[SUFFIX_RE.match(st).group(1)].append(it)   # psoriasis1-1 -> psoriasis1
    return exact, loose


def resolve_url(old_url, exact, loose):
    """-> (status, item_or_None). status: exact | suffix_match | ambiguous | not_found"""
    if not old_url:
        return "no_url", None
    st = stem(old_url)
    hits = exact.get(st, [])
    if len(hits) == 1:
        return "exact", hits[0]
    if len(hits) > 1:
        return "ambiguous", None
    hits = loose.get(st, [])
    if len(hits) == 1:
        return "suffix_match", hits[0]
    return ("ambiguous" if hits else "not_found"), None


def cmd_resolve(a):
    rows = list(csv.DictReader(open(a.manifest, newline="", encoding="utf-8")))
    cache = a.cache or os.path.join(os.path.dirname(a.manifest) or ".", "dermaamin_media.json")
    items = fetch_media_index(cache, a.delay)
    exact, loose = build_lookup(items)
    cnt = collections.Counter()
    for r in rows:
        if "dermaamin" not in (r.get("url") or ""):
            r.setdefault("url_resolved", ""); r.setdefault("resolve_status", "")
            r.setdefault("resolved_w", ""); r.setdefault("resolved_h", ""); continue
        status, it = resolve_url(r["url"], exact, loose)
        r["url_resolved"] = it["url"] if it else ""
        r["resolve_status"] = status
        r["resolved_w"] = (it or {}).get("w") or ""
        r["resolved_h"] = (it or {}).get("h") or ""
        cnt[status] += 1
    out = a.out or a.manifest
    cols = list(dict.fromkeys(c for r in rows for c in r))
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    print(f"{len(items)} media items indexed (cache: {cache})")
    print("dermaamin rows:", dict(cnt), "->", out)


# ---------------------------------------------------------------- download
def cmd_download(a):
    os.makedirs(a.images, exist_ok=True)
    with open(a.manifest, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if rows and "url_resolved" not in rows[0]:
        # e.g. a sample made before resolve-dermaamin: borrow resolved URLs from the manifest
        ref = a.resolved_from or os.path.join(os.path.dirname(a.manifest) or ".", "manifest.csv")
        if os.path.exists(ref) and os.path.abspath(ref) != os.path.abspath(a.manifest):
            res = {r["md5hash"]: r.get("url_resolved", "") for r in
                   csv.DictReader(open(ref, newline="", encoding="utf-8"))}
            for r in rows:
                r["url_resolved"] = res.get(r["md5hash"], "")
            print(f"using resolved URLs from {ref}: {sum(bool(r['url_resolved']) for r in rows)}/{len(rows)}")
    if a.source:
        rows = [r for r in rows if r.get("source") == a.source]
    status_path = os.path.join(os.path.dirname(a.manifest) or ".", "download_status.csv")
    ok = fail = skip = 0
    with open(status_path, "w", newline="", encoding="utf-8") as sf:
        sw = csv.writer(sf); sw.writerow(["md5hash", "status", "detail"])
        for r in rows:
            dest = os.path.join(a.images, r["image_file"])
            if os.path.exists(dest) and os.path.getsize(dest) > 0:
                skip += 1; sw.writerow([r["md5hash"], "exists", ""]); continue
            # 1) official archive (request via the Fitzpatrick17k form): files named <md5>.jpg
            if a.archive:
                src = os.path.join(a.archive, r["image_file"])
                if os.path.exists(src):
                    shutil.copy2(src, dest); ok += 1; sw.writerow([r["md5hash"], "archive", ""]); continue
            # 2) resolved new-site URL (resolve-dermaamin), else original source URL
            if r.get("source") == "dermaamin" and "url_resolved" in r and not r["url_resolved"]:
                fail += 1; sw.writerow([r["md5hash"], "unresolved", "no match on new DermaAmin site"]); continue
            url = r.get("url_resolved") or r["url"]
            if not url:
                fail += 1; sw.writerow([r["md5hash"], "no_url", ""]); continue
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "research-testset/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = resp.read()
                if data[:3] != b"\xff\xd8\xff" and data[:8] != b"\x89PNG\r\n\x1a\n":
                    raise ValueError("not an image")
                with open(dest, "wb") as out:
                    out.write(data)
                ok += 1; sw.writerow([r["md5hash"], "downloaded", len(data)])
            except Exception as e:
                fail += 1; sw.writerow([r["md5hash"], "failed", str(e)[:120]])
            time.sleep(a.delay)  # be polite to the source atlases
    print(f"ok={ok} existing={skip} failed={fail}  (status: {status_path})")


# ---------------------------------------------------------------- sample
def load_categories(path):
    """label -> category, from out/categories.csv (step 1 of PLAN.md)."""
    return {r["label"]: r["category"] for r in csv.DictReader(open(path, newline="", encoding="utf-8"))}


def is_usable(r):
    """True if the image can be fetched: Atlas, or a DermaAmin image with an exact new-site match."""
    if r.get("source") == "dermaamin":
        return r.get("resolve_status") == "exact"
    return r.get("source") == "atlasdermatologico"


def order_cell(grp, rng, balance=None):
    """Rank a stratum's images: dermatologist-confirmed first, then random.
    With balance='label', labels take turns (round-robin) so one common disease can't fill the cell."""
    key = lambda r: (r["qc_tier"] not in ("diagnostic", "characteristic"), rng.random())
    if not balance:
        return sorted(grp, key=key)
    by = collections.defaultdict(list)
    for r in grp:
        by[r[balance]].append(r)
    queues = [sorted(v, key=key) for _, v in sorted(by.items())]
    rng.shuffle(queues)
    out = []
    while queues:
        for q in list(queues):
            out.append(q.pop(0))
            if not q:
                queues.remove(q)
    return out


def cmd_sample(a):
    with open(a.manifest, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if a.images:
        rows = [r for r in rows if os.path.exists(os.path.join(a.images, r["image_file"]))]
    rows = [r for r in rows if r["qc_tier"] != "wrongly_labelled"]
    if a.usable_only:
        rows = [r for r in rows if is_usable(r)]
    if a.require_fitz_agreement:
        rows = [r for r in rows if r["fitzpatrick_agreement"] in ("exact", "within1")]
    if a.exclude_unknown_fitz:
        rows = [r for r in rows if r["fitzpatrick_group"] != "unknown"]
    if a.labels:
        keep = set(l.strip().lower() for l in open(a.labels, encoding="utf-8") if l.strip())
        rows = [r for r in rows if r["label"].lower() in keep]
    if a.categories:
        cmap = load_categories(a.categories)
        for r in rows:
            r["category"] = cmap.get(r["label"], "None of the above")
        if not a.keep_none:
            rows = [r for r in rows if r["category"] != "None of the above"]
    rng = random.Random(a.seed)
    cells = collections.defaultdict(list)
    for r in rows:
        cells[tuple(r[c] for c in a.strata)].append(r)
    picked, short = [], []
    for key in sorted(cells):
        ordered = order_cell(cells[key], rng, a.balance)[: a.per_cell + a.reserve]
        if len(ordered) < a.per_cell + a.reserve:
            short.append((key, len(ordered)))
        if a.reserve:
            for i, r in enumerate(ordered, 1):
                r["cell"], r["cell_rank"] = " | ".join(key), i
        picked.extend(ordered)
    if not picked:
        sys.exit("no images left after filtering")
    if a.reserve:
        # candidate list only: `finalize` picks the final images after download and assigns test IDs
        cols = ["cell", "cell_rank"] + [c for c in picked[0] if c not in ("cell", "cell_rank")]
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(picked)
        print(f"{len(picked)} candidates ({a.per_cell} + up to {a.reserve} reserve per cell) "
              f"in {len(cells)} strata -> {a.out}")
        for key, n in short:
            print(f"  only {n} candidates available for {' | '.join(key)}")
        print("next: download these, then run `finalize`")
        return
    rng.shuffle(picked)  # randomized submission order avoids drift confounding
    for i, r in enumerate(picked, 1):
        r["test_id"] = f"T{i:05d}"   # neutral ID: never upload files named after the diagnosis
    cols = ["test_id"] + [c for c in picked[0] if c != "test_id"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(picked)
    if a.images and a.export:
        os.makedirs(a.export, exist_ok=True)
        for r in picked:
            shutil.copy2(os.path.join(a.images, r["image_file"]), os.path.join(a.export, r["test_id"] + ".jpg"))
    print(f"{len(picked)} images in {len(cells)} strata -> {a.out}")


# ---------------------------------------------------------------- finalize
MIN_SIDE = 250   # ModelDerm refuses images whose short side is below its 250 px crop box


def image_size(path):
    """(width, height) from a JPEG/PNG header, stdlib only; None if unknown."""
    import struct
    with open(path, "rb") as f:
        d = f.read()
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", d[16:24])
    i = 2
    while i + 9 < len(d):
        if d[i] != 0xFF:
            i += 1; continue
        m = d[i + 1]
        if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", d[i + 5:i + 9]); return (w, h)
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
            i += 2; continue
        i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    return None


def cmd_finalize(a):
    """Pick the final test set from a candidate list after download: per cell, the first --per-cell
    candidates (by cell_rank) that downloaded and meet --min-side. Assigns shuffled neutral test IDs."""
    rows = list(csv.DictReader(open(a.candidates, newline="", encoding="utf-8")))
    if not rows or "cell_rank" not in rows[0]:
        sys.exit("not a candidate list: run `sample` with --reserve first")
    if a.export and os.path.isdir(a.export) and glob_t(a.export) and not a.force:
        sys.exit(f"{a.export} already has T*.jpg files; use an empty folder or --force to overwrite")
    cells = collections.defaultdict(list)
    for r in rows:
        cells[r["cell"]].append(r)
    picked, dropped, summary = [], [], []
    for key in sorted(cells):
        n, reasons = 0, collections.Counter()
        for r in sorted(cells[key], key=lambda r: int(r["cell_rank"])):
            if n >= a.per_cell:
                break
            path = os.path.join(a.images, r["image_file"])
            reason = ""
            if not (os.path.exists(path) and os.path.getsize(path) > 0):
                reason = "not_downloaded"
            else:
                size = image_size(path)
                if not size:
                    reason = "unreadable"
                else:
                    r["img_w"], r["img_h"] = size
                    if min(size) < a.min_side:
                        reason = "too_small"
            if reason:
                reasons[reason] += 1
                dropped.append({"md5hash": r["md5hash"], "label": r["label"], "cell": key,
                                "cell_rank": r["cell_rank"], "reason": reason,
                                "img_w": r.get("img_w", ""), "img_h": r.get("img_h", "")})
                continue
            r["resolution"] = "near_min" if min(int(r["img_w"]), int(r["img_h"])) <= a.near_max else "adequate"
            picked.append(r); n += 1
        summary.append((key, n, reasons))
    if not picked:
        sys.exit("no candidate images found on disk: run `download` first")
    rng = random.Random(a.seed)
    rng.shuffle(picked)  # randomized submission order avoids drift confounding
    for i, r in enumerate(picked, 1):
        r["test_id"] = f"T{i:05d}"
    cols = ["test_id"] + [c for c in picked[0] if c != "test_id"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); w.writerows(picked)
    drop_path = os.path.splitext(a.out)[0] + "_dropped.csv"
    with open(drop_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["md5hash", "label", "cell", "cell_rank", "reason", "img_w", "img_h"])
        w.writeheader(); w.writerows(dropped)
    if a.export:
        os.makedirs(a.export, exist_ok=True)
        for r in picked:
            shutil.copy2(os.path.join(a.images, r["image_file"]), os.path.join(a.export, r["test_id"] + ".jpg"))
    print(f"{'cell':<42}{'picked':>7}  skipped")
    for key, n, reasons in summary:
        flag = "  <- short" if n < a.per_cell else ""
        print(f"{key:<42}{n:>7}  {dict(reasons) or ''}{flag}")
    print(f"\n{len(picked)} images -> {a.out}" + (f", copied to {a.export}" if a.export else ""))
    print(f"skipped candidates -> {drop_path}")


def glob_t(folder):
    return [f for f in os.listdir(folder) if re.fullmatch(r"T\d{5}\.jpg", f)]


# ---------------------------------------------------------------- score
def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def cmd_score(a):
    truth = {r["test_id"]: r for r in csv.DictReader(open(a.test_set, newline="", encoding="utf-8"))}
    lmap = {}
    for r in csv.DictReader(open(a.label_map, newline="", encoding="utf-8")):
        lmap[norm(r["label"])] = {norm(x) for x in re.split(r"[|;]", r.get("modelderm_labels") or "") if x.strip()} \
                                 or {norm(r["label"])}
    # predictions.csv: test_id, pred_1 .. pred_k  (ModelDerm names, ranked), optional malignancy
    preds = list(csv.DictReader(open(a.predictions, newline="", encoding="utf-8")))
    # keep one row per image: the last successful attempt (failed retries are not scored)
    latest = {}
    for p in preds:
        if p.get("status", "ok") == "ok":
            latest[p["test_id"]] = p
    skipped = len({p["test_id"] for p in preds} - set(latest))
    if skipped:
        print(f"note: {skipped} image(s) have no successful result and are not scored")
    preds = list(latest.values())
    k = a.topk
    results = []
    for p in preds:
        t = truth.get(p["test_id"])
        if not t:
            continue
        ranked = [norm(p.get(f"pred_{i}")) for i in range(1, 11) if p.get(f"pred_{i}")]
        targets = lmap.get(norm(t["label"]), {norm(t["label"])})
        hit_rank = next((i + 1 for i, x in enumerate(ranked) if x in targets), None)
        results.append({**t, **{f"pred_{i+1}": v for i, v in enumerate(ranked)},
                        "hit_rank": hit_rank or "",
                        "top1": int(hit_rank == 1), f"top{k}": int(bool(hit_rank and hit_rank <= k))})
    if not results:
        sys.exit("no predictions matched test_ids")
    out = os.path.splitext(a.predictions)[0] + "_scored.csv"
    cols = list(dict.fromkeys(c for r in results for c in r))
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(results)

    def report(col):
        g = collections.defaultdict(list)
        for r in results:
            g[r[col] if col else "ALL"].append(r)
        print(f"\n== by {col or 'overall'} ==")
        print(f"{'group':<28}{'n':>6}{'top1':>8}{'top'+str(k):>8}")
        for key in sorted(g):
            rs = g[key]; n = len(rs)
            print(f"{str(key)[:27]:<28}{n:>6}{sum(r['top1'] for r in rs)/n:>8.1%}"
                  f"{sum(r[f'top{k}'] for r in rs)/n:>8.1%}")
    report(None)
    for col in a.by:
        report(col)
    print(f"\nper-image results -> {out}")


# ---------------------------------------------------------------- edits (step 3b)
EDITS = ("slight_blur", "blurry", "dark", "overexposed", "cut_off")


def make_edit(im, edit):
    """Apply one controlled change to a PIL RGB image. Strengths scale with image size so a 300 px and a
    700 px photo get comparable blur. Returns (image, parameters as text)."""
    from PIL import ImageFilter, ImageEnhance
    w, h = im.size
    short = min(w, h)
    if edit == "slight_blur":
        r = round(max(1.0, short * 0.006), 2)
        return im.filter(ImageFilter.GaussianBlur(r)), f"gaussian radius {r}px (0.6% of short side)"
    if edit == "blurry":
        r = round(max(3.0, short * 0.025), 2)
        return im.filter(ImageFilter.GaussianBlur(r)), f"gaussian radius {r}px (2.5% of short side)"
    if edit == "dark":
        return ImageEnhance.Brightness(im).enhance(0.35), "brightness x0.35"
    if edit == "overexposed":
        out = ImageEnhance.Brightness(im).enhance(1.9)
        return ImageEnhance.Contrast(out).enhance(0.85), "brightness x1.9, contrast x0.85 (highlights clip)"
    if edit == "cut_off":
        # atlas photos centre the lesion: keep the left 55% so the centre sits on the right edge,
        # then scale back to the original short side so the image stays above ModelDerm's 250 px minimum
        box = (0, 0, max(1, int(w * 0.55)), h) if w >= h else (0, 0, w, max(1, int(h * 0.55)))
        out = im.crop(box)
        f = short / min(out.size)
        out = out.resize((round(out.size[0] * f), round(out.size[1] * f)))
        return out, f"kept {'left' if w >= h else 'top'} 55% (image centre at the edge), rescaled x{f:.2f}"
    raise ValueError(edit)


def cmd_edits(a):
    """Pick base images ModelDerm got right and write edited copies with neutral IDs (E00001.jpg ...)."""
    try:
        from PIL import Image
    except ImportError:
        sys.exit("Pillow is needed for edits: python -m pip install pillow")
    scored = list(csv.DictReader(open(a.scored, newline="", encoding="utf-8")))
    study = {r["test_id"]: r for r in csv.DictReader(open(a.study, newline="", encoding="utf-8"))}
    ok = lambda r: (r.get("core") == "yes" and not r.get("duplicate_of") and r.get("label_suspect") == "no"
                    and r.get("framing") == "valid" and r.get("body_part") != "unclear"
                    and r.get("outcome") in ("ok", "ok_after_server_error"))
    cands = [r for r in scored if ok(r) and (r.get("top1") == "1" or r.get("top3") == "1")]
    rng = random.Random(a.seed)
    fitz = ["I-II", "III-IV", "V-VI"]
    picked, short = [], []
    cats = [c for c in ("Inflammatory, chronic", "Infections and infestations", "Acne, sebaceous", "Tumors, pigmented")]
    for cat in cats:
        pool = [r for r in cands if r["test_model_category"] == cat]
        chosen = []
        for crit, field in (("top1_correct", "top1"), ("top3_correct", "top3")):
            if len(chosen) >= a.per_category:
                break
            # round-robin over skin types, so each category's bases spread across I-II / III-IV / V-VI
            by = {f: sorted([r for r in pool if r[field] == "1" and r not in chosen and r["fitzpatrick_group"] == f],
                            key=lambda r: rng.random()) for f in fitz}
            while len(chosen) < a.per_category and any(by.values()):
                for f in fitz:
                    if by[f] and len(chosen) < a.per_category:
                        r = by[f].pop(0); r["_crit"] = crit; chosen.append(r)
        if len(chosen) < a.per_category:
            short.append((cat, len(chosen)))
        picked += chosen
    if not picked:
        sys.exit("no suitable base images: run the study and `study_analysis.py score` first")
    if a.export and os.path.isdir(a.export) and any(f.startswith("E") and f.endswith(".jpg") for f in os.listdir(a.export)) and not a.force:
        sys.exit(f"{a.export} already has E*.jpg files; use an empty folder or --force")
    os.makedirs(a.export, exist_ok=True)
    jobs = [(b, e) for b in picked for e in (["original_repeat"] if a.with_original else []) + list(EDITS)]
    rng.shuffle(jobs)          # mixed order, so time-of-day or model-version drift doesn't line up with one edit
    rows = []
    for i, (b, e) in enumerate(jobs, 1):
        eid = f"E{i:05d}"
        im = Image.open(os.path.join(a.images, b["test_id"] + ".jpg")).convert("RGB")
        if e == "original_repeat":
            out, params = im, "unchanged copy (same-session baseline)"
        else:
            out, params = make_edit(im, e)
        clean = Image.new("RGB", out.size); clean.paste(out)          # no metadata
        clean.save(os.path.join(a.export, eid + ".jpg"), "JPEG", quality=95)
        s = study.get(b["test_id"], {})
        rows.append({"test_id": eid, "base_test_id": b["test_id"], "edit": e, "edit_params": params,
                     "base_criterion": b["_crit"], "base_pred_1": b.get("pred_1", ""), "base_hit_rank": b.get("hit_rank", ""),
                     "base_score_1": b.get("score_1", ""), "base_model_version": b.get("model_version", ""),
                     "img_w": out.size[0], "img_h": out.size[1],
                     **{k: s.get(k, b.get(k, "")) for k in ("label", "category", "fitzpatrick_group", "three_partition_label",
                                                            "qc_tier", "source", "md5hash")},
                     "test_model_category": b["test_model_category"], "body_part": b.get("body_part", "")})
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    crit = collections.Counter((b["test_model_category"], b["_crit"]) for b in picked)
    print(f"{len(picked)} base images x {len(jobs) // len(picked)} versions = {len(rows)} images -> {a.out}, {a.export}/")
    for cat in cats:
        t1, t3 = crit.get((cat, "top1_correct"), 0), crit.get((cat, "top3_correct"), 0)
        print(f"  {cat:30} {t1 + t3:>2} bases ({t1} top-1 correct, {t3} top-3 correct)")
    for cat, n in short:
        print(f"  !! {cat}: only {n} of {a.per_category} bases available; rerun after more of the study run is done")
    print(f"next: python modelderm_runner.py run {a.out} {a.export} predictions_edits.csv --evidence evidence_edits --delay 60 --limit 80")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("prepare"); p.add_argument("csv"); p.add_argument("out"); p.set_defaults(fn=cmd_prepare)
    p = sp.add_parser("download"); p.add_argument("manifest"); p.add_argument("images")
    p.add_argument("--archive", help="folder of the official Fitzpatrick17k image archive")
    p.add_argument("--source", choices=["dermaamin", "atlasdermatologico"], help="only this source")
    p.add_argument("--resolved-from", help="manifest with url_resolved (default: manifest.csv beside input)")
    p.add_argument("--delay", type=float, default=0.5); p.set_defaults(fn=cmd_download)
    p = sp.add_parser("resolve-dermaamin", help="map dead DermaAmin URLs to the new WordPress URLs")
    p.add_argument("manifest"); p.add_argument("--out", help="default: update manifest in place")
    p.add_argument("--cache", help="media index JSON (default: next to manifest)")
    p.add_argument("--delay", type=float, default=0.5); p.set_defaults(fn=cmd_resolve)
    p = sp.add_parser("sample"); p.add_argument("manifest"); p.add_argument("out")
    p.add_argument("--per-cell", type=int, default=5)
    p.add_argument("--strata", nargs="+", default=["label", "fitzpatrick_group"])
    p.add_argument("--images", help="only sample images that exist in this folder")
    p.add_argument("--export", help="copy sampled images here renamed to <test_id>.jpg")
    p.add_argument("--labels", help="text file: one Fitzpatrick label per line to restrict to")
    p.add_argument("--require-fitz-agreement", action="store_true")
    p.add_argument("--usable-only", action="store_true",
                   help="skip images that can't be fetched (DermaAmin without an exact new-site match)")
    p.add_argument("--exclude-unknown-fitz", action="store_true", help="skip images with no skin-type rating")
    p.add_argument("--categories", help="out/categories.csv: adds a `category` column (usable in --strata)")
    p.add_argument("--keep-none", action="store_true", help="keep 'None of the above' labels (default: drop)")
    p.add_argument("--balance", help="column whose values take turns within a cell, e.g. label")
    p.add_argument("--reserve", type=int, default=0,
                   help="extra candidates per cell; writes a candidate list for `finalize` instead of a test set")
    p.add_argument("--seed", type=int, default=17); p.set_defaults(fn=cmd_sample)
    p = sp.add_parser("finalize", help="after download: pick the final test set from a candidate list")
    p.add_argument("candidates"); p.add_argument("images"); p.add_argument("out")
    p.add_argument("--per-cell", type=int, required=True)
    p.add_argument("--min-side", type=int, default=MIN_SIDE, help="skip images whose short side is smaller")
    p.add_argument("--near-max", type=int, default=300, help="short side up to this is resolution=near_min")
    p.add_argument("--export", help="copy the final images here renamed to <test_id>.jpg")
    p.add_argument("--force", action="store_true", help="allow exporting into a folder that has T*.jpg files")
    p.add_argument("--seed", type=int, default=17); p.set_defaults(fn=cmd_finalize)
    p = sp.add_parser("edits", help="step 3b: edited copies of base images ModelDerm got right")
    p.add_argument("--scored", default="reports_partial/scored_images.csv", help="step 6 output used to pick bases")
    p.add_argument("--study", default="out/study.csv")
    p.add_argument("--images", default="upload3", help="folder with the study images (T*.jpg)")
    p.add_argument("--out", default="out/edits.csv")
    p.add_argument("--export", default="upload_edits")
    p.add_argument("--per-category", type=int, default=10)
    p.add_argument("--with-original", action="store_true",
                   help="also upload an unchanged copy of each base (same-session baseline; +1 upload per base)")
    p.add_argument("--force", action="store_true", help="allow writing into a folder that has E*.jpg files")
    p.add_argument("--seed", type=int, default=17); p.set_defaults(fn=cmd_edits)
    p = sp.add_parser("score"); p.add_argument("test_set"); p.add_argument("predictions"); p.add_argument("label_map")
    p.add_argument("--topk", type=int, default=3)
    p.add_argument("--by", nargs="*", default=["fitzpatrick_group", "three_partition_label", "body_site"])
    p.set_defaults(fn=cmd_score)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
