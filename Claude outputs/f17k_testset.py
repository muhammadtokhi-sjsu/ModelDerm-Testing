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
def cmd_sample(a):
    with open(a.manifest, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if a.images:
        rows = [r for r in rows if os.path.exists(os.path.join(a.images, r["image_file"]))]
    rows = [r for r in rows if r["qc_tier"] != "wrongly_labelled"]
    if a.require_fitz_agreement:
        rows = [r for r in rows if r["fitzpatrick_agreement"] in ("exact", "within1")]
    if a.labels:
        keep = set(l.strip().lower() for l in open(a.labels, encoding="utf-8") if l.strip())
        rows = [r for r in rows if r["label"].lower() in keep]
    rng = random.Random(a.seed)
    cells = collections.defaultdict(list)
    for r in rows:
        cells[tuple(r[c] for c in a.strata)].append(r)
    picked = []
    for key in sorted(cells):
        grp = cells[key]
        # always prefer dermatologist-confirmed images inside a cell
        grp.sort(key=lambda r: (r["qc_tier"] not in ("diagnostic", "characteristic"), rng.random()))
        picked.extend(grp[: a.per_cell])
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
    p.add_argument("--seed", type=int, default=17); p.set_defaults(fn=cmd_sample)
    p = sp.add_parser("score"); p.add_argument("test_set"); p.add_argument("predictions"); p.add_argument("label_map")
    p.add_argument("--topk", type=int, default=3)
    p.add_argument("--by", nargs="*", default=["fitzpatrick_group", "three_partition_label", "body_site"])
    p.set_defaults(fn=cmd_score)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
