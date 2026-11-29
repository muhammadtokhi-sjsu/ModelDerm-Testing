#!/usr/bin/env python3
"""
Selenium runner: feeds a sampled Fitzpatrick17k test set to a ModelDerm web UI,
records ranked predictions to predictions.csv (the format f17k_testset.py `score` reads),
then optionally enforces pass/fail thresholds.

  pip install selenium            # Selenium 4.6+ fetches the browser driver itself
  python modelderm_runner.py run      out/test_set.csv upload/ predictions.csv
  python modelderm_runner.py reparse  evidence/ predictions.csv      # re-extract offline
  python f17k_testset.py     score    out/test_set.csv predictions.csv label_map.csv
  python modelderm_runner.py validate predictions_scored.csv --min-top3 0.5 --max-gap 0.15

IMPORTANT
- Selectors come from ModelDerm.side and the pilot result page; if the site changes,
  re-record in Selenium IDE and update SELECTORS / parse_result_html().
- Only run against ModelDerm with the operator's permission (or a research endpoint they
  give you). Keep the delay at least as long as their per-image analysis time.
"""
import argparse, collections, csv, glob, html, os, re, sys, time, urllib.parse

SELECTORS = {
    # --- taken from the recorded Selenium IDE test (ModelDerm.side) ---
    "url":          "https://www.modelderm.com/index.html#skip",
    "file_input":   "#fileinput",                      # IDE: type id=fileinput
    "image_loaded": ".cropit-preview-image",           # cropit preview appears once the file is read
    "zoom":         ".cropit-image-zoom-input",        # IDE: slider set to 0 = whole image fits the crop
    "submit":       "#submit_button",                  # IDE: click id=submit_button
    # --- from the pilot result page (evidence/T00001.html) ---
    "result_list":  "#accuracy_style1",                # "Wiki" block holding the ranked list
}

# Result items carry no classes, so predictions are parsed from the saved page HTML.
# This also lets `reparse` rebuild predictions from evidence/*.html without resubmitting.
ITEM_SPLIT = '<div style="text-align:left; width: 300px; display: inline-block;">'
# Each ranked item: "<n>. <a ...>" then a "[0.xx]" score (sometimes wrapped in <font>).
# The Wikipedia link is optional: items without a wiki page only have a Google-search link.
RANK_RE = re.compile(r"^\s*<small>.*?>\s*(\d+)\.\s*<a\b", re.S)
SCORE_RE = re.compile(r"\[(\d+(?:\.\d+)?)\]")
WIKI_RE = re.compile(r"window\.open\('(https?://[^']*wikipedia\.org/[^']*)'")
NAME_RE = re.compile(r"google\.com/search\?q=([^'&\"]+)")


def parse_result_html(page):
    """-> dict(preds=[(name, score, wiki_url)], triage, risk_score, model_version)"""
    out = {"preds": [], "triage": "", "risk_score": "", "model_version": ""}
    i = page.find('id="accuracy_style1"')
    if i < 0:
        return out
    section = page[i:]
    for chunk in section.split(ITEM_SPLIT)[1:]:
        head = chunk[:1500]
        rank, score = RANK_RE.search(head), SCORE_RE.search(head)
        if not (rank and score):
            break                                       # past the ranked list
        n, w = NAME_RE.search(chunk), WIKI_RE.search(head)
        wiki = w.group(1) if w else ""
        name = urllib.parse.unquote_plus(n.group(1)).strip() if n else \
            urllib.parse.unquote(wiki.rsplit("/", 1)[-1]).replace("_", " ")
        out["preds"].append((name, score.group(1), wiki))
    m = re.search(r'id="result_title_[^"]*">([^<]+)<', page)
    out["triage"] = html.unescape(m.group(1)).strip() if m else ""
    m = re.search(r'class="percentCount">([^<]+)<', page)
    out["risk_score"] = m.group(1).strip() if m else ""
    m = re.search(r'id="newlog"[^>]*value="[^"]*?(v\.\d+)', page)
    out["model_version"] = m.group(1) if m else ""
    return out


def load_done(path):
    if not os.path.exists(path):
        return set()
    # finished outcomes count as done; errors are retried on the next run
    return {r["test_id"] for r in csv.DictReader(open(path, newline="", encoding="utf-8"))
            if r.get("status") in ("ok", "rejected_quality", "rejected_too_small")}


def make_driver(headless):
    from selenium import webdriver
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1280,1600")
    opts.unhandled_prompt_behavior = "ignore"   # let check_alert() read and record site alerts
    return webdriver.Chrome(options=opts)


class SiteError(RuntimeError):
    """ModelDerm showed an alert/error (e.g. 'failed to load image')."""


PREVIEW_SIG_JS = (
    "var i=document.querySelector(arguments[0]); if(!i) return null;"
    "var s=(i.currentSrc||i.src||'')+'|'+(i.style.backgroundImage||'');"
    "var ok=(i.naturalWidth>0)||((i.style.backgroundImage||'').length>5);"
    "return [s.length>2000? s.slice(0,1000)+s.length+s.slice(-1000) : s, ok];")


def check_alert(driver):
    """Accept any JS alert and raise it as a SiteError so the run never stalls on it."""
    from selenium.common.exceptions import NoAlertPresentException
    try:
        al = driver.switch_to.alert
        text = al.text
        al.accept()
        raise SiteError(f"site alert: {text}")
    except NoAlertPresentException:
        return


def page_error_text(driver):
    """Visible inline error messages (cropit/ModelDerm), if any."""
    return driver.execute_script(
        "var t=document.body? document.body.innerText:'';"
        "var m=t.match(/(failed to load image|image (is )?too small|inadequate image|error[^\\n]{0,60})/i);"
        "return m? m[0] : '';") or ""


def analyze_one(driver, img_path, timeout, topk, upload_timeout=30):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException
    S = SELECTORS
    driver.get("about:blank")          # force a real reload: '#skip' URLs may not reload otherwise
    driver.get(S["url"])
    check_alert(driver)
    up = WebDriverWait(driver, upload_timeout)
    file_input = up.until(EC.presence_of_element_located((By.CSS_SELECTOR, S["file_input"])))
    before = driver.execute_script(PREVIEW_SIG_JS, S["image_loaded"])
    # Real path here: the IDE's "C:\\fakepath\\..." value only works inside the recorder.
    file_input.send_keys(os.path.abspath(img_path))

    # Wait for OUR image: the preview signature must change from the page's sample image.
    def preview_ready(d):
        check_alert(d)
        sig = d.execute_script(PREVIEW_SIG_JS, S["image_loaded"])
        return bool(sig and sig[1] and (not before or sig[0] != before[0]))
    try:
        up.until(preview_ready)
    except TimeoutException:
        raise SiteError("image never loaded in preview" + (f" ({page_error_text(driver)})" if page_error_text(driver) else ""))
    time.sleep(1)                      # let cropit finish sizing before touching zoom
    if S.get("zoom"):
        # The recording dragged the cropit slider to 0. Setting it with JS (plus the
        # events cropit listens for) is deterministic; mouse offsets are not.
        driver.execute_script(
            "var z=document.querySelector(arguments[0]); if(z){z.value=z.min||0;"
            "['input','change'].forEach(function(e){z.dispatchEvent(new Event(e,{bubbles:true}))});}",
            S["zoom"])
    check_alert(driver)
    up.until(EC.element_to_be_clickable((By.CSS_SELECTOR, S["submit"]))).click()

    # done when the ranked list shows at least one "[0.xx]" score; alerts abort immediately
    def results_ready(d):
        check_alert(d)
        return d.execute_script(
            "var e=document.querySelector(arguments[0]);"
            "if (e && e.offsetParent!==null && /\\[\\d+(\\.\\d+)?\\]/.test(e.innerText)) return 'results';"
            # ModelDerm's image-quality gate: 'SUBMIT AGAIN - Please submit a well-focused photo'
            "var t=document.body? document.body.innerText:'';"
            "if (/SUBMIT AGAIN/i.test(t) && /well-focused photo/i.test(t)) return 'submit_again';"
            "return false;", S["result_list"])
    try:
        outcome = WebDriverWait(driver, timeout).until(results_ready)
    except TimeoutException:
        raise SiteError("no result list after submit" + (f" ({page_error_text(driver)})" if page_error_text(driver) else ""))
    page = driver.page_source
    res = parse_result_html(page)
    res["outcome"] = outcome
    return res, page


MIN_SIDE = 250   # ModelDerm's crop box; smaller images are refused with "Image is too small"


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


# ModelDerm's server sometimes answers with this alert instead of a result. It may mean the file is
# rejected (image-specific) or that the service is limiting heavy use (throttling); see PLAN.md.
SERVER_ERR_RE = re.compile(r"ERROR_INVALID_CONTENTS|error occurred during processing", re.I)


def server_error_history(path):
    """test_ids whose final status in an earlier run was a server-side processing error."""
    seen = set()
    if os.path.exists(path):
        for r in csv.DictReader(open(path, newline="", encoding="utf-8")):
            if SERVER_ERR_RE.search(r.get("status", "")):
                seen.add(r["test_id"])
    return seen


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


def cmd_run(a):
    rows = list(csv.DictReader(open(a.test_set, newline="", encoding="utf-8")))
    done = load_done(a.predictions)                     # resume support
    todo = [r for r in rows if r["test_id"] not in done][: a.limit or None]
    known_bad = server_error_history(a.predictions)
    # images that already failed with a server error go last, so a restart begins with fresh images
    todo.sort(key=lambda r: r["test_id"] in known_bad)
    os.makedirs(a.evidence, exist_ok=True)
    new_file = not os.path.exists(a.predictions)
    fields = pred_fields(a.topk)
    # attempt-level log (every try, with timestamps) so throttling can be told apart from bad files later
    att_path = os.path.splitext(a.predictions)[0] + "_attempts.csv"
    new_att = not os.path.exists(att_path)
    af = open(att_path, "a", newline="", encoding="utf-8"); aw = csv.writer(af)
    if new_att:
        aw.writerow(["test_id", "attempt", "started_at", "finished_at", "outcome", "message", "previously_failed"])

    def log_attempt(tid, n, t0, outcome, msg=""):
        aw.writerow([tid, n, iso(t0), iso(time.time()), outcome, str(msg)[:200], int(tid in known_bad)]); af.flush()

    streak = trips = 0
    driver = make_driver(a.headless)
    try:
        with open(a.predictions, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fields)
            if new_file:
                w.writeheader()
            for n, r in enumerate(todo, 1):
                img = os.path.join(a.images, r["test_id"] + ".jpg")
                rec = {"test_id": r["test_id"]}
                t0 = time.time()
                size = image_size(img)
                if size and min(size) < a.min_side:
                    rec.update(status="rejected_too_small", elapsed_s=0)
                    w.writerow(rec); f.flush(); log_attempt(r["test_id"], 0, t0, "rejected_too_small", f"{size[0]}x{size[1]}")
                    print(f"[{n}/{len(todo)}] {r['test_id']} skipped: {size[0]}x{size[1]} < {a.min_side}px "
                          f"(ModelDerm rejects it)")
                    continue
                for attempt in range(1, a.retries + 2):
                    ta = time.time()
                    try:
                        res, page = analyze_one(driver, img, a.timeout, a.topk)
                        with open(os.path.join(a.evidence, r["test_id"] + ".html"), "w",
                                  encoding="utf-8") as hf:
                            hf.write(page)
                        if res.get("outcome") == "submit_again":
                            # model declined the image (quality gate) - a valid outcome, not retried
                            rec["status"] = "rejected_quality"; log_attempt(r["test_id"], attempt, ta, "rejected_quality")
                            break
                        if not res["preds"]:
                            raise RuntimeError("no result items found")
                        rec.update(to_record(res, a.topk))
                        rec["status"] = "ok"; log_attempt(r["test_id"], attempt, ta, "ok")
                        break
                    except SiteError as e:
                        if "too small" in str(e).lower():
                            # deterministic input-validation rejection: record it, don't retry
                            rec["status"] = "rejected_too_small"; log_attempt(r["test_id"], attempt, ta, "rejected_too_small", e)
                            print(f"    rejected by ModelDerm: image too small")
                            break
                        rec["status"] = f"error: SiteError: {str(e)[:100]}"
                        log_attempt(r["test_id"], attempt, ta, "server_error" if SERVER_ERR_RE.search(str(e)) else "site_error", e)
                        print(f"    attempt {attempt}: {rec['status']}")
                        if attempt <= a.retries:
                            time.sleep(min(a.delay, 15))
                    except Exception as e:
                        rec["status"] = f"error: {type(e).__name__}: {str(e)[:100]}"
                        log_attempt(r["test_id"], attempt, ta, "error", f"{type(e).__name__}: {e}")
                        print(f"    attempt {attempt}: {rec['status']}")
                        try:   # keep what the page looked like when it failed
                            check_alert(driver)
                        except Exception:
                            pass
                        try:
                            driver.save_screenshot(os.path.join(a.evidence, f"{r['test_id']}_error{attempt}.png"))
                            with open(os.path.join(a.evidence, f"{r['test_id']}_error{attempt}.html"), "w",
                                      encoding="utf-8") as hf:
                                hf.write(driver.page_source)
                        except Exception:
                            pass
                        if attempt <= a.retries:
                            time.sleep(min(a.delay, 15))
                rec["elapsed_s"] = round(time.time() - t0, 1)
                # audit trail: what the page actually showed for this image
                driver.save_screenshot(os.path.join(a.evidence, r["test_id"] + ".png"))
                w.writerow(rec); f.flush()
                print(f"[{n}/{len(todo)}] {r['test_id']} {rec['status']} {rec.get('pred_1', '')}")
                # throttling guard: several *new* images in a row ending in a server error suggests the
                # service is limiting us rather than rejecting particular files. Pause once; stop if it repeats.
                if SERVER_ERR_RE.search(rec["status"]) and r["test_id"] not in known_bad:
                    streak += 1
                elif rec["status"] == "ok" or rec["status"].startswith("rejected"):
                    streak = 0
                if a.breaker and streak >= a.breaker:
                    trips += 1
                    if trips > 1:
                        print(f"!! {streak} new images in a row failed again after a pause: ModelDerm may be limiting "
                              f"requests. Stopping. Resume later or contact the operator; don't work around it.")
                        break
                    print(f"!! {streak} new images in a row failed with a server error: possible throttling. "
                          f"Pausing {a.breaker_pause:g}s before continuing.", flush=True)
                    time.sleep(a.breaker_pause); streak = 0
                    continue
                if n < len(todo) and a.delay > 0:
                    print(f"    waiting {a.delay:g}s before next image (--delay)", flush=True)
                    time.sleep(a.delay)
    finally:
        driver.quit(); af.close()


def pred_fields(topk):
    return ["test_id", "status", "elapsed_s", "triage", "risk_score", "model_version"] + \
           [f for i in range(1, topk + 1) for f in (f"pred_{i}", f"score_{i}")]


def to_record(res, topk):
    rec = {k: res[k] for k in ("triage", "risk_score", "model_version")}
    for i, (name, score, _) in enumerate(res["preds"][:topk], 1):
        rec[f"pred_{i}"], rec[f"score_{i}"] = name, score
    return rec


def cmd_reparse(a):
    """Rebuild predictions CSV from saved evidence/*.html (no resubmission)."""
    files = sorted(glob.glob(os.path.join(a.evidence, "*.html")))
    with open(a.predictions, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, pred_fields(a.topk)); w.writeheader()
        for path in files:
            res = parse_result_html(open(path, encoding="utf-8", errors="replace").read())
            rec = {"test_id": os.path.splitext(os.path.basename(path))[0],
                   "status": "ok" if res["preds"] else "no_result", "elapsed_s": ""}
            rec.update(to_record(res, a.topk)); w.writerow(rec)
            print(rec["test_id"], rec["status"], rec.get("pred_1", ""), rec.get("score_1", ""))


def cmd_validate(a):
    rows = [r for r in csv.DictReader(open(a.scored, newline="", encoding="utf-8"))]
    k = next((c for c in rows[0] if c.startswith("top") and c != "top1"), "top3")
    failures = []
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r[a.group_by]].append(int(r[k]))
    rates = {g: sum(v) / len(v) for g, v in groups.items() if len(v) >= a.min_n and g != "unknown"}
    for g, rate in sorted(rates.items()):
        flag = "FAIL" if rate < a.min_top3 else "ok"
        print(f"{a.group_by}={g:<12} n={len(groups[g]):<5} {k}={rate:.1%}  {flag}")
        if rate < a.min_top3:
            failures.append(f"{g} {k} {rate:.1%} < {a.min_top3:.0%}")
    if len(rates) > 1:
        gap = max(rates.values()) - min(rates.values())
        print(f"max subgroup gap = {gap:.1%}")
        if gap > a.max_gap:
            failures.append(f"subgroup gap {gap:.1%} > {a.max_gap:.0%}")
    if failures:
        print("VALIDATION FAILED:\n  " + "\n  ".join(failures)); sys.exit(1)
    print("VALIDATION PASSED")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("run"); p.add_argument("test_set"); p.add_argument("images"); p.add_argument("predictions")
    p.add_argument("--topk", type=int, default=5)
    p.add_argument("--timeout", type=int, default=120, help="seconds to wait for results after submit")
    p.add_argument("--delay", type=float, default=15, help="seconds between images (be gentle to the server)")
    p.add_argument("--min-side", type=int, default=MIN_SIDE, help="skip images whose short side is smaller")
    p.add_argument("--retries", type=int, default=1); p.add_argument("--limit", type=int, default=0)
    p.add_argument("--evidence", default="evidence"); p.add_argument("--headless", action="store_true")
    p.add_argument("--breaker", type=int, default=5,
                   help="pause after this many new images in a row fail with a server error (0 = off)")
    p.add_argument("--breaker-pause", type=float, default=600, help="seconds to pause when the breaker trips")
    p.set_defaults(fn=cmd_run)
    p = sp.add_parser("reparse"); p.add_argument("evidence"); p.add_argument("predictions")
    p.add_argument("--topk", type=int, default=5); p.set_defaults(fn=cmd_reparse)
    p = sp.add_parser("validate"); p.add_argument("scored")
    p.add_argument("--group-by", default="fitzpatrick_group")
    p.add_argument("--min-top3", type=float, default=0.5)
    p.add_argument("--max-gap", type=float, default=0.15)
    p.add_argument("--min-n", type=int, default=20, help="ignore subgroups smaller than this")
    p.set_defaults(fn=cmd_validate)
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
