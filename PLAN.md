# ModelDerm testing: next steps

Branch: `pilot2-resume` · Drafted 2026-11-29

This plan moves the project from the pilot (one image per disease) to a **targeted study**. The study compares ModelDerm's accuracy across **four disease categories** and **three Fitzpatrick skin-type groups**, and adds validation, charts and per-image context labels.

---

## Summary

| # | Step | Who | Output | Est. time |
|---|---|---|---|---|
| 0 | Housekeeping: commit pilot 2 results, add `.gitignore` | Claude | clean branch | done |
| 1 | Map the 114 labels to the 4 categories | Claude drafts, team reviews | `out/categories.csv` | done |
| 2 | Re-sample the study set from the manifest | Claude builds, you download | `out/study.csv`, `upload3/` | done |
| 3 | Run ModelDerm on the study set | You (runs on your PC) | `predictions_study.csv`, `predictions_study_attempts.csv`, `evidence3/` | **paused: ModelDerm throttling** (159 of 516 done; see below) |
| 3b | Edited-image condition test (blur, lighting, framing) | Claude builds, you run | `upload_edits/`, `predictions_edits.csv` | scripts built (branch `step3b-edits`); uploads wait for the main run |
| 4 | Context labels (AI-derived) | Claude | `review/annotations.csv` | done (AI-derived, not human-verified) |
| 5 | Label map: ModelDerm names to Fitzpatrick labels | Claude | `label_map.csv` | done (AI-derived, not human-verified) |
| 6 | Scoring with more metrics (Option A) | Claude | `reports/` (scored_images, metrics, consistency, summary.md) | built and tested on partial data; final run after step 3 |
| 7 | Pass/fail gates (Option C) | Claude | `reports/validation.md` | built and tested on partial data |
| 8 | PNG charts (Option 1) | Claude | `reports/charts/*.png` | built and tested on partial data |
| 9 | Interactive dashboard (Option 3) | Claude | `reports/dashboard.html` + published snapshot | built; snapshot published (partial data) |
| 10 | Write-up and README update | Team / Claude | README, report | — |

Steps 3 and 4 can run at the same time. Step 4 only needs the images, not ModelDerm's results.

---

## Decisions

Aligned with the team's **test model** (disease-category diagram and image-context diagram) on 2026-11-29.

| Topic | Decision |
|---|---|
| Images per category × skin-type group | 43 sampled (516 total) |
| Main results | **Core labels only**, the labels that match the test model's categories. The other labels are reported as **supplementary** results. All 516 images are uploaded either way. |
| Infections | The test model's examples (warts, shingles, ringworm) are **not in Fitzpatrick17k**. The category is kept as **Infections and infestations**, all nine of its labels count as core, and ModelDerm's failure on infestations is a key finding. |
| Tumors | Core = **Tumors, pigmented** as in the test model (melanoma, basal cell carcinoma, nevi). SCC, actinic keratosis, seborrheic keratosis, Kaposi sarcoma and dermatofibroma are supplementary. |
| Borderline labels | Category coherence over group size (step 1) |
| Body part | Report **all 10 detailed values**: face, scalp, torso, arms & legs, hands & feet, skin folds, genital/groin, oral/lips/mucosa, generalized, unclear |
| Resolution | Existing data only. **Below minimum:** pilot 2 (7 images under 250 px, refused by ModelDerm). **Exactly minimum:** 250–300 px short side (33 study images). **Adequate:** over 300 px (483). |
| Sharpness, lighting, framing | Tested with **edited copies** of 40 study images (new step 3b), since atlas photos almost never show these conditions |
| Skin tone | Fitzpatrick I–II / III–IV / V–VI; V–VI is the under-represented group |
| Unknown skin type | Excluded from sampling |

**Core images per group** (exact copies removed):

| Test-model category | I–II | III–IV | V–VI |
|---|---|---|---|
| Inflammatory, chronic | 20 | 20 | 21 |
| Infections and infestations | 42 | 40 | 42 |
| Acne, sebaceous | 33 | 31 | 37 |
| Tumors, pigmented | 31 | 32 | **20** |

That's 380 core images and 136 supplementary. Groups are uneven (20–42), so confidence intervals matter more than raw gaps.

---|---|
| Images per category × skin-type group | **40** (480 total). Alternative: 25 (300 total) |
| Name of the "Infections, viral" category | **Infections and infestations**. The dataset has no warts, shingles or ringworm labels. |
| Squamous cell carcinoma, actinic keratosis, seborrheic keratosis, Kaposi sarcoma | Widen "Tumors, pigmented" to **Skin tumors** and include them. This lifts the V–VI tumor pool from 61 to 165 images. |
| Include "none of the above" images? | **No** for the main study. A small baseline slice can be added later. |
| Unknown skin type | **Excluded** from sampling |

---

## Step 0: Housekeeping (optional)

- **Pilot 2 is complete** (run finished 2026-11-29). Commit `predictions_pilot2.csv` on this branch. It's a useful sanity check for steps 5–8 before the study run.
- **`.gitignore`** ignores Python caches only. Images, uploads and evidence stay tracked so the team can get everything from GitHub. Fitzpatrick17k is CC BY-NC-SA 3.0, so keep the repo non-commercial (preferably private).

## Step 1: Category table

Map each of the 114 Fitzpatrick labels to one category. Category comes from the **ground-truth label**, never from looking at the image, because judging disease from the image is the thing being tested.

| Category | Owner | Labels (provisional) |
|---|---|---|
| Inflammatory, chronic | Likhita | eczema, dyshidrotic eczema, allergic contact dermatitis, psoriasis, pustular psoriasis, urticaria, lichen planus, lichen simplex, neurodermatitis, prurigo nodularis, pityriasis rubra pilaris, pityriasis lichenoides chronica |
| Infections and infestations | Conlyn | scabies, Lyme disease, tick bite, tungiasis, myiasis, nematode infection, pediculosis lids, folliculitis, paronychia |
| Acne, sebaceous | Muhammad | acne, acne vulgaris, rosacea, rhinophyma, perioral dermatitis, seborrheic dermatitis, hidradenitis |
| Skin tumors | Saima | melanoma (4 labels), basal cell carcinoma (3 variants), nevi (4), squamous cell carcinoma, actinic keratosis, seborrheic keratosis, Kaposi sarcoma, dermatofibroma |
| None of the above | — | the remaining 70 labels |

**Deliverable:** `out/categories.csv`, one row per label: `label, category, owner`, the dataset's own groupings, usable image counts per skin-type group, and `notes`. Rows are sorted by category. Borderline calls are marked `REVIEW:` in `notes` and listed first in each category. Each owner checks their own rows. To move a label, edit its `category` and `owner` cells.

**Status (2026-11-29):** done. 44 labels in the four categories, 70 in None of the above. **Core flag added:** `core` = yes/no and `test_model_category` mark the labels that match the test model (see Decisions). The core labels are: Inflammatory: eczema, dyshidrotic eczema, allergic contact dermatitis, psoriasis, pustular psoriasis, urticaria. Infections: all nine. Acne: acne, acne vulgaris, rosacea, rhinophyma, seborrheic dermatitis. Tumors, pigmented: four melanoma, three basal cell carcinoma and four nevus labels.

Earlier note: Borderline labels were decided in favour of **category coherence over group size**: only dermatofibroma moved (into Skin tumors), and the reason for each decision is in `notes`.

**Consequence for step 2:** Acne, sebaceous has only 49 usable V–VI images. Sample all 49 and accept that this group will end up with about 40 usable results after rejections. Report it as the smallest group.

## Step 2: Re-sample the study set

No re-scraping is needed. `out/manifest.csv` already lists all 13,599 usable images. The manifest has no image sizes, so the 250 px check has to happen after download. Sampling is therefore done in two passes.

1. **Candidates (done).** The new `sample` options join `out/categories.csv` and rank up to 63 candidates per category × skin-type group (43 + 20 reserve):
   ```powershell
   python "Claude outputs\f17k_testset.py" sample out\manifest.csv out\study_candidates.csv `
       --categories out\categories.csv --strata category fitzpatrick_group `
       --per-cell 43 --reserve 20 --balance label `
       --usable-only --require-fitz-agreement --exclude-unknown-fitz --seed 17
   ```
   - `--balance label`: labels take turns within each group, so one common disease can't fill it. Within a label, dermatologist-confirmed images come first.
   - `--usable-only`: skips DermaAmin images with no exact new-site match. `--require-fitz-agreement` keeps images whose two skin-type ratings agree within 1. `--exclude-unknown-fitz` drops unrated images.
   - Result: 738 candidates (Acne V–VI has only 45). 31 are already downloaded from the pilots.
2. **Download and finalize (you, on your PC; the sandbox can't reach the image sites):**
   `powershell -ExecutionPolicy Bypass -File .\study_prep.ps1`
   - downloads the candidates into `out\images` (re-runnable; existing files are skipped)
   - `finalize` keeps, per group, the first 43 candidates by rank that downloaded and have a short side of at least 250 px. It adds `img_w`, `img_h` and `resolution` (`near_min` up to 400 px, else `adequate`), assigns shuffled neutral IDs, writes `out\study.csv`, and copies the images to `upload3\T00001.jpg`, …
   - skipped candidates and the reason (`not_downloaded`, `too_small`, `unreadable`) go to `out\study_dropped.csv`. Groups that come up short are marked in the console.

Excluding images under 250 px removes ModelDerm's size rejections from the study. Pilot 2 already documents that behaviour (7 of 95 images), so the study can focus on the quality gate (about 7% in pilot 2), and 43 per group should leave about 40 usable results.

**Status (2026-11-29):** done. **516 images, all 12 groups at 43.** 691 downloaded, 16 failed. 51 candidates were skipped (39 too small, 12 not downloaded), mostly in Infections. Checks: no duplicate images, `upload3/` matches `study.csv`, 104 images dermatologist-confirmed, 78 malignant. V–VI acne: acne 21, acne vulgaris 16, seborrheic dermatitis 3, hidradenitis 3. 64% of images fall in the 250–400 px `near_min` band, so the resolution bands may need tightening at report time; `img_w` and `img_h` are kept, so bands can be re-cut without re-running.

**Candidate pool per group** (usable, skin-type ratings agree, not marked wrongly labelled):

| Category | I–II | III–IV | V–VI |
|---|---|---|---|
| Inflammatory, chronic | 922 | 713 | 478 |
| Infections and infestations | 349 | 410 | 160 |
| Acne, sebaceous | 540 | 228 | **45** |
| Skin tumors | 997 | 618 | 154 |

V–VI acne is the limiting group: 45 images, 20 of the first 43 are the label "acne", and there are no rosacea images. All 45 are used as candidates, so this group will likely end a few images short of 43.

## Step 3: Run ModelDerm

```powershell
python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3
```

- About 20 s per image, so roughly 2.7 h for 480 images. It can be stopped and resumed at any time.
- Rejections ("SUBMIT AGAIN", too small) are logged as their own statuses and reported separately from misclassifications.
- **Before a run this size**, consider letting ModelDerm's operator know, as the README suggests.

### Service-side errors and possible throttling

**What happened (2026-11-29).** From about image 150, ModelDerm sometimes answered with the alert *"An error occurred during processing … ERROR_INVALID_CONTENTS"* instead of a result. Six images so far (T00156, T00159–T00162, T00168) never succeeded, even across restarts and with a 30-second gap. Images between them kept succeeding.

**Conclusion: throttling (likely).** A manual test at 13:43 settled it. **T00157, which ModelDerm had analysed successfully earlier, failed with the same error when uploaded by hand.** So the service is refusing uploads in general, not particular files. About 150 images went through in the first hour (one every ~20 s, starting 12:24). Refusals began around 13:15 and became near-total by 13:40. The earlier interleaved successes were most likely the limit starting to apply gradually. All failures from that period are labelled `possibly_throttled`, not `server_rejected`.

**Plan for the remaining ~357 images:**
1. **Stop the run** and let the limit reset. Don't keep sending requests while refused.
2. **Before resuming,** upload one known-good image by hand (e.g. T00157). Resume only if it works.
3. **Resume in smaller, slower sessions** that stay well under the observed rate:
   `python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3 --delay 60 --limit 80`
   That's about 80 images per session (~1.5 h at one per minute), with a long break between sessions (e.g. a few hours, or one session per day). The throttling guard stops a session if refusals return. The previously refused images are at the end of the queue and get retried in the last session.
4. **Contact the operator.** Email the ModelDerm team, explain the university QA study, and ask about acceptable volume or a research endpoint. Their answer goes in the write-up.
5. **Step 3b (200 edited images) waits** until the main run is done. Run it under the same session limits, or shrink it if time is short.

At this pace the main run needs about 4–5 sessions. Results so far (159 images) can be used to keep building and testing steps 6–9 in the meantime.

**Original two explanations** (kept for the record):



| Explanation | Supporting evidence | Against |
|---|---|---|
| **Image-specific rejection:** the server can't process these files | Same images fail in every session; neighbours succeed; a fresh image (T00166) succeeded right after five failures | Files look ordinary (normal JPEG, size and metadata) |
| **Throttling:** the service limits heavy use and reports it with a misleading message | Failures began after about 150 uploads in an hour | Interleaved successes; a longer gap didn't help |

**Runner safeguards** (`modelderm_runner.py`; both copies updated; active from the next restart):
- **Every attempt is logged** with start and finish times to `predictions_study_attempts.csv`. Outcomes are `ok`, `rejected_quality`, `rejected_too_small`, `server_error`, `site_error` or `error`. Timing patterns are what separate throttling (failures clustered in time, across many images) from bad files (the same images fail whenever they're tried).
- **Images that already failed with a server error go to the end** of the queue on restart, so a restart no longer opens with minutes of known failures.
- **Throttling guard:** if 5 *new* images in a row end in a server error (`--breaker 5`), the runner pauses 10 minutes (`--breaker-pause 600`). If it happens again after the pause, it **stops** with a message.
- **Policy:** if the service is limiting use, we respect it. No switching networks, browsers or accounts to get around it. Instead, slow down, spread the remaining images over sessions, and contact the operator (see Limitations in the README).

**Checks still to run:**
1. ~~Re-send a previously successful image by hand.~~ **Done 13:43: it failed, so throttling is likely.**
2. *(Lower priority now that throttling is likely.)* After the main run, retry any failures that remain with re-saved plain-JPEG copies:
   `python modelderm_runner.py run out\retry_reencoded.csv upload3_reencoded predictions_study.csv --evidence evidence3` (add T00168 and any later failures to `out/retry_reencoded.csv` first).

**How these outcomes are labelled in step 6** (from `predictions_study.csv` plus the attempts log):

| Outcome label | Rule | Used in accuracy? |
|---|---|---|
| `ok` | Got a result | yes |
| `ok_after_server_error` | Server error(s), then a result on a later try | yes, flagged |
| `rejected_quality` / `rejected_too_small` | ModelDerm's own gates | no; reported as rejection rates |
| `server_rejected` | Never succeeded after tries in at least 2 separate sessions, including the re-saved copy, with no throttling signs at the time | no; reported as a third rejection type, by group |
| `possibly_throttled` | Server errors inside a burst (the guard tripped, or most images in that time window failed), never successfully retried | no; excluded and listed. Retry in a later session if possible |
| `error_other` | Timeouts and other script or site errors | no; listed |

Rejection rates are reported per category and per skin type, as rejections may not be evenly spread. A sensitivity line also shows accuracy with all server rejections counted as misses.

## Step 3b: Edited-image condition test

The test model lists image conditions (blurry, slight blur, dark, overexposed, lesion cut off at the edge) that clinical atlas photos almost never show. They are tested with **controlled edits**: the same photo is uploaded with exactly one thing changed, and the result is compared with the original.

1. **Pick 40 base images** (10 per core category, spread over skin types) that ModelDerm got right in the step 3 run. Skip copies, suspect labels, collages and close-ups marked `unclear`.
2. **Make 5 edited copies of each** (200 uploads, about 70 min):

   | Edit | Test-model condition | How |
   |---|---|---|
   | `slight_blur` | Slight blur at threshold | Gaussian blur, small radius (scaled to image size) |
   | `blurry` | Blurry | Gaussian blur, large radius |
   | `dark` | Dark | Brightness reduced to about 40% |
   | `overexposed` | Overexposed | Brightness and exposure raised until highlights clip |
   | `cut_off` | Lesion cut off at edge | Crop so the image centre (where atlas lesions sit) lands on the frame edge |

3. **Neutral IDs** (`E00001.jpg` …) in `upload_edits/`, with `out/edits.csv` recording the base image and the edit. Run with the same runner:
   `python modelderm_runner.py run out\edits.csv upload_edits predictions_edits.csv --evidence evidence_edits`
4. **Measure** for each condition: whether ModelDerm still gets it right, how far the correct diagnosis drops in the ranking, the change in confidence, and how often it shows "SUBMIT AGAIN". Report this per category and per skin type.

Limits: only 40 base images (10 per category), and the edits are synthetic. They show how *sensitive* the model is to each condition, not how often the condition occurs in real use. Blur strength may need one quick calibration so that "slight blur" sits near ModelDerm's quality gate.

**Status (2026-11-29): scripts built and tested on the `step3b-edits` branch; uploads wait for the main run.**

- **Generator:** `python "Claude outputs/f17k_testset.py" edits --scored reports/scored_images.csv --with-original`
  - Picks up to 10 bases per core category from images ModelDerm got right (top answer correct), round-robin across skin types. It skips copies, suspect labels, collages, distant shots and "unclear" close-ups.
  - Where a category has too few, it fills with bases whose correct answer was in the top 3 (`base_criterion = top3_correct`). If still short, it says so rather than padding.
  - Writes `out/edits.csv` (base, edit, parameters, base result) and `upload_edits/E00001.jpg` … (shuffled order, neutral IDs, no metadata).
  - Run it **after the main run**, on the final `reports/scored_images.csv`, so it has the most bases to choose from. On the 159 partial results only 33 bases qualify: Infections 5, Inflammatory 8, Acne 10, Tumors 10.
- **Edits** (strength scales with image size; checked visually; every edited image stays ≥ 263 px short side):

  | Edit | How |
  |---|---|
  | `slight_blur` | Gaussian blur, radius 0.6% of the short side (subtle) |
  | `blurry` | Gaussian blur, radius 2.5% of the short side |
  | `dark` | brightness × 0.35 |
  | `overexposed` | brightness × 1.9, contrast × 0.85 (highlights clip) |
  | `cut_off` | keep the left (or top) 55% so the image centre, where atlas lesions sit, lands on the edge; rescaled to the original short side |
  | `original_repeat` | with `--with-original`: an unchanged copy, uploaded in the same session as the edits |

- **Recommended: `--with-original`.** ModelDerm serves several model versions per upload, and the base results come from an earlier session. The unchanged copy gives a same-session baseline and shows how much answers vary with no change at all. It costs 1 upload per base: 6 × 40 = 240 uploads, about 4 h at `--delay 60`, so run it over 3 sessions with `--limit 80`.
- **Upload:** `python modelderm_runner.py run out\edits.csv upload_edits predictions_edits.csv --evidence evidence_edits --delay 60 --limit 80`. Same rules as the main run: one person at a time, after the main run, check that T00157 works first.
- **Analysis:** `score` picks up `out/edits.csv` + `predictions_edits.csv` automatically (options `--edits-csv`, `--edits-predictions`). It adds a step 3b section to `summary.md` (per condition: quality-gate rate, still correct top-1 for top-1 bases, still in top 3, mean rank change, mean confidence change, same-model-version share). It writes `edits_scored.csv` and `edits_metrics.csv` (also by category and by skin type), and `report` draws `12_edited_image_test.png`. `run_report.ps1` needs no change.
- **Compared with no change (added 2026-11-29):** each edit is compared with the photo's main-run result and, more fairly, with the unchanged copy from the same session. Quality-gate refusals count as misses. Changes in top-1, top-3, rank and confidence in the correct answer are paired per photo, with 95% intervals. They go in `summary.md` (*Compared with no change*), `edits_metrics.csv` (also by category and skin type), charts 12–16 and a new step 3b section in the dashboard.
- **Tested** with simulated results in a scratch folder (nothing uploaded).
- **Limits:** only 10 bases per category (fewer for Infections); synthetic edits measure sensitivity, not real-world frequency; `cut_off` can't remove a lesion that fills the frame (e.g. generalized rashes), and its rescaling adds slight softness.

## Step 4: Context labels (draft-and-check)

Most fields are filled automatically. Only body part and quality exceptions need someone to look at the image.

| Field | Values | Filled by |
|---|---|---|
| `category` | 4 categories (from step 1) | label table |
| `resolution` | `below_min` (< 250 px short side, rejected) · `near_min` (250–400 px) · `adequate` (> 400 px) | pixel size, computed |
| `skin_tone` | I–II · III–IV · V–VI (V–VI = under-represented) | dataset's dermatologist ratings |
| `sharpness`, `lighting`, `framing` | `valid` by default; exceptions: `blurry`, `slight_blur`, `dark`, `overexposed`, `cut_off` | default, Claude flags exceptions |
| `body_part` | face · scalp · torso · arms & legs · hands & feet (palms, soles, nails) · skin folds · genital/groin · oral/lips/mucosa · generalized/multiple · unclear (close-up) | Claude drafts |
| `label_suspect` | yes/no, for images that clearly don't match their label | Claude flags |
| `confidence`, `note` | high/low, free text | Claude |

For charts, body part can be grouped back into the original five: face, torso, arms & legs, hands & feet, scalp/folds.

**How it works**

1. **Auto-fill** (script): category, resolution, skin tone, quality fields set to `valid`.
2. **Draft** (Claude, ~1.5 h for 480 images): views each `T*.jpg` **without seeing its diagnosis**, so the label can't influence the guess, and fills body part, confidence, any quality exception, and `label_suspect`.
3. **Check** (team; skipped for now, see status below): one review page that runs locally on your PC (`review/annotate.html`). It shows a thumbnail grid with the draft values in dropdowns, low-confidence and flagged images first, and a filter by owner so each teammate reviews their own category. Confirm or change, then press **Export** to save `annotations.csv`. The page is never published, because the images can't be redistributed.
4. **Merge**: each field records `auto`, `ai_draft`, `human_confirmed` or `human_changed`. The share of drafts that were changed is reported in the methods section.

Estimated review time: about 3 s per confirmed image and longer for changes, so 45–60 min for 480 images, split across four people.

**Reporting:** body part uses **all 10 detailed values** (team decision). Resolution is now **three levels**: `near_min` = 250–300 px short side ("exactly minimum", 33 images), `adequate` = over 300 px, and "below minimum" from pilot 2 (7 images, never accepted). The `finalize` default `--near-max` is now 300.

**Status (2026-11-29): done. AI-derived, not human-verified.** To save time, the team decided to skip the human check and **use the AI drafts as the final context labels**. Every row of `review/annotations.csv` records this in `annotation_method` ("AI-derived (Claude, blind to diagnosis); not human-verified"), and `source_body_part` is `ai_derived`. The write-up must say so (see step 10). The review page and merge script stay in `review/` in case a human check is added later.

- **Drafted** all 516 images blind to diagnosis, from contact sheets showing only test IDs: 324 high and 192 low confidence. Body part: face 132, unclear 101, hands & feet 98, arms & legs 69, torso 54, skin folds 19, scalp 15, genital/groin 11, generalized 10, oral 7.
- **New framing values** found while drafting: `collage` (7 images, several photos in one frame), `distant` (4, lesion too small to see) and `not_clinical` (1: T00315 is a histology slide, suggest excluding).
- **Duplicates.** An image-similarity scan plus visual check found **16 exact copies** (`duplicate_of` = the copy kept) and **27 same-patient groups** (`patient_group`, 59 images). Count each copy once when scoring, and treat same-patient images as clustered.
- **Possible label problems (`label_suspect`):** T00073 (eyelid lice label, pubic-area photo), T00391 (hidradenitis label, foot photo), T00195/T00435 (same photo labelled rhinophyma vs rosacea), T00315 (histology).
- **Skin-type conflicts:** three exact copies have different Fitzpatrick ratings on each copy: T00062/T00503 (V–VI vs I–II), T00004/T00438 (III–IV vs V–VI), T00195/T00435 (I–II vs III–IV). All six are `label_suspect = check`. Report this as evidence of skin-type label noise in Fitzpatrick17k.
- **Files** (all in `review/`):
  - `annotations_draft.csv`: auto-filled fields plus the AI drafts
  - `body_part_drafts.csv`: the raw drafts
  - `annotate.html`: the review page
  - `build_review_page.py`: rebuilds the page from the draft CSV
  - `merge_annotations.py`: combines the team's exports

**Optional human review (not done):** open `review/annotate.html` in Chrome or Edge from the project folder (it reads images from `upload3/`). Enter your name, pick your name under **Owner**, check the flagged cards first, then use **Show: All not yet reviewed** and **Confirm visible unflagged** to clear the rest. Press **Export CSV** and save the file as `review/annotations_<name>.csv`. Progress is kept in the browser between sessions. When all four exports are in, run `python review/merge_annotations.py` to write `review/annotations.csv` and print the agreement rate for the methods section.

## Step 5: Label map

ModelDerm uses its own disease names. Claude drafts `label_map.csv` by matching the names ModelDerm returns (and their Wikipedia links in the saved pages) to the labels in the study, and marks uncertain matches. You review the marked rows.

Example: `nummular eczema` → `Nummular eczema|Nummular dermatitis`.

**Status (2026-11-29): done. AI-derived, not human-verified.** `label_map.csv` covers the 44 study labels. The other 70 labels are left blank and fall back to exact-name matching.
- `modelderm_labels` lists every ModelDerm name that counts as correct; `score` reads this column.
- **Generic answers count as correct** (team decision): `Skin Cancer` for the malignant labels and actinic keratosis, `Melanocytic nevus` for nevus subtypes, `Rosacea` for rhinophyma and perioral dermatitis, `Insect bite` for bites and infestations, `Eczema`/`Chronic eczema` for eczema types. They are also listed separately in `generic_matches`, so a strict score (specific names only) can still be reported.
- `mapping_method` says "AI-derived (Claude); not human-verified" for every mapped row.
- **Effect** on the first 85 study images: top-1 accuracy 16.5% with exact names vs 49.4% with the map.
- **Model shortcoming: infections and infestations.** ModelDerm has never returned the specific name for 8 mapped labels (so far: Lyme disease, myiasis, nematode infection, pediculosis lids, pityriasis rubra pilaris, rhinophyma, tick bite, tungiasis; six of the eight are infections or infestations). These are tracked as `specific_name_seen_in_output` = `not yet`. It labels these photos as warts, cysts or "normal skin", so it appears unable to recognise most parasitic infestations. **This is treated as a significant shortcoming of the model:** these images stay in all main results, Infections and infestations is reported at its true (low) accuracy, and the gap is a headline finding in the write-up. An out-of-vocabulary breakdown may be shown only to explain the result, never to replace it. Refresh the column when the run finishes.

## Step 6: Scoring (Option A)

Extend `f17k_testset.py score` to report, overall and by any column:

- top-1, top-3 and top-5 accuracy, and **mean reciprocal rank** (how high the right answer appears on average)
- **category-level accuracy**: whether the prediction falls in the right category, even if the exact disease is wrong
- **missed malignancies**: malignant images with no malignant diagnosis in the top 5, and whether triage still said DERMATOLOGIST
- **rejection rate** per group (does "SUBMIT AGAIN" happen more on some skin types?)
- **calibration**: confidence score compared with how often the model is actually right
- **95% confidence intervals** (Wilson) on every rate

Results are also reported **per label within each category**. The disease mix differs between skin types (for example, V–VI acne is almost all "acne", and V–VI tumors are mostly melanoma and BCC), so a category-level gap could partly be a disease-mix effect.

**Outcome labels:** every image gets one outcome label from the table in *Service-side errors and possible throttling* (step 3). Accuracy is computed on `ok` and `ok_after_server_error` only. All rejections and errors are reported as rates by group, with a sensitivity line counting server rejections as misses.

**Core vs supplementary:** every table and chart is produced for **core labels** first; these are the main results that mirror the test model. The same breakdowns for the 136 supplementary images are reported in a separate section. Breakdowns follow the test model's context categories: skin type, body part (10 values), resolution (3 levels; below minimum from pilot 2), and the edited-image conditions from step 3b.

**Rules for duplicates and suspect labels:**
- Images with `duplicate_of` set are **left out of accuracy and fairness numbers** (each photo counts once). They are used only for a consistency check: does ModelDerm give the same result for the same photo?
- Images in a `patient_group` are not independent; note this when reading confidence intervals.
- Report results **with and without** `label_suspect` ≠ `no`. Leave the six skin-type-conflict images out of skin-type comparisons.
- Results broken down by body part or image quality rest on AI-derived labels, and are reported as such.

**Status (2026-11-29): built and tested.** Script: `Claude outputs/study_analysis.py` (standard library only).
- Final run: `python "Claude outputs/study_analysis.py" score`, which writes to `reports/`.
- Test runs: add `--out reports_partial`. That folder is for checking the code only; don't quote numbers from it.
- **Outputs:** `scored_images.csv` (one row per image with outcome label, generic/strict/category hit ranks and malignancy check), `metrics.csv` (every breakdown with n, k, value and 95% Wilson interval), `consistency.csv` (duplicate photo pairs) and `summary.md` (readable tables: core first, then the suspect-label-free view, rejections, missed malignancies, calibration, consistency, supplementary).
- **Verified** on 159 results: 10 hand-checked images matched; copies counted once (123 → 122); skin-type-conflict images left out of skin-type tables; overall core top-1/top-3 (48.4% / 51.6%, n = 122) identical to the original `score` command.
- **New finding: ModelDerm serves several model versions.** Four version tags (v.20250523, v.20250622, v.20250624, v.20250626) alternate from one upload to the next. The service apparently spreads requests across servers running different models, so the same photo can be judged by different models. Results are broken down by version, and the consistency check records which version answered each copy. This goes in the write-up (findings and limitations).

## Step 7: Pass/fail gates (Option C)

Extend `modelderm_runner.py validate` to apply rules to any column. Proposed defaults, to be agreed by the team:

| Rule | Threshold |
|---|---|
| Top-3 accuracy per skin-type group | ≥ 50% |
| Largest gap between skin-type groups (top-3) | ≤ 15 points |
| Same two rules per category × skin-type group | report only (groups too small to gate) |
| Missed malignancies | report, with a count |
| Groups with fewer than 20 images | reported, not gated |

**Output:** a PASS/FAIL table in the console and in `reports/validation.md`. It exits with code 1 on failure, so it can be used in CI.

**Status (2026-11-29): built and tested.**
- Command: `python "Claude outputs/study_analysis.py" validate` (add `--out reports_partial` for test data). It reads the step 6 `metrics.csv` and writes `validation.md` next to it.
- Exit code 1 if a gated rule fails, so it can run in CI.
- **Gated rules** (core labels, all-images view, top-3 with generic answers counted): top-3 at least 50% in every skin-type group with at least 20 images, and a gap of at most 15 points between the best and worst skin-type group. The gap row also says whether the confidence intervals overlap, i.e. whether the gap is statistically clear or could be chance.
- **Report-only rows** ("meets" / "misses"): skin-type gaps within each category, per-category accuracy, groups under 20 images, and missed malignancies. Missed malignancies can be made a gate with `--max-missed-malignant 0.1`.
- Options: `--metric` (e.g. `strict_top3`), `--view clean`, `--min-acc`, `--max-gap`, `--min-n`.
- Test run on partial data (159 results): FAIL. III–IV and V–VI fall just below 50% top-3, and the I–II vs V–VI gap is 17 points with overlapping intervals. This is for testing only; the verdict comes from the full run.

## Step 8: PNG charts (Option 1)

A new `report` command writes `reports/*.png`. Charts include error bars.

- accuracy by skin-type group, by test-model category, and by category × skin type (core labels; supplementary in a separate set)
- accuracy and rejection rate for each edited-image condition vs the unedited original (step 3b)
- accuracy by body part (10 values), resolution (below / exactly / above minimum), dermatologist-confirmed vs unreviewed
- confusion matrix of malignant / benign / non-neoplastic
- rejection rate by group
- calibration plot (confidence vs accuracy)
- per-label accuracy within each category

Needs `matplotlib` on your PC (`python -m pip install matplotlib`).

**Status (2026-11-29): built and tested.** Command: `python "Claude outputs/study_analysis.py" report [--out reports_partial]`. It reads the step 6 output and writes 11 PNGs plus an index (`charts/README.md`, viewable on GitHub) to `<out>/charts/`. It rebuilds everything from scratch on each run, so it only needs re-running when data changes. Needs `matplotlib` (`python -m pip install matplotlib`; `run_report.ps1` installs it if missing).

| File | Shows |
|---|---|
| `01_accuracy_by_category.png` | Top-1 and top-3 by test-model category |
| `02_accuracy_by_skin_type.png` | Top-1 and top-3 by Fitzpatrick group |
| `03_category_by_skin_type.png` | Skin types compared within each category (small multiples) |
| `04_generic_vs_strict.png` | Effect of counting generic answers |
| `05_accuracy_by_body_part.png` | 10 body-part values (AI-derived) |
| `06_accuracy_by_resolution.png` | Exactly minimum vs adequate; below minimum noted from pilot 2 |
| `07_outcomes.png` | Results, quality-gate rejections and throttling refusals by group |
| `08_confusion_partition.png` | Malignant / benign / non-neoplastic confusion matrix |
| `09_calibration.png` | Confidence vs actual accuracy |
| `10_accuracy_by_label.png` | Every core diagnosis label, by category |
| `11_accuracy_by_model_version.png` | Accuracy per ModelDerm model version |

Every chart shows 95% intervals and n, and is stamped **PARTIAL RUN** in red while images are missing. Colours come from the validated reference palette, with visible value labels on every mark. The step 3b chart is added when that data exists.

**One command for steps 6–8:** `powershell -ExecutionPolicy Bypass -File .\run_report.ps1` (add `-Out reports_partial` while the run is incomplete). It runs score, validate and report in order and prints the verdict.

## Step 9: Interactive dashboard (Option 3)

A private dashboard with filters for category, skin type, body part, resolution and review status. Charts and a per-image table (prediction, ground truth, hit/miss, confidence) update together. It includes **no images**, to respect the licence. The per-image table refers to test IDs, which you can look up in `evidence3/` locally. You can share it with your instructor or team when ready. It's refreshed after each run.

**Status (2026-11-29): built (Option C: local working copy plus published snapshot).**
- **Working copy, refreshed automatically:** `python "Claude outputs/study_analysis.py" dashboard [--out reports_partial]` writes `<out>/dashboard.html`, a single self-contained file (template: `Claude outputs/dashboard_template.html`). `run_report.ps1` runs it as step 4/4, so it is rebuilt with every analysis run.
  - Filters: labels (core / supplementary / all), scoring (generic / strict), label quality, category, skin type, body part, resolution.
  - Content: headline tiles; accuracy by category, skin type, category × skin type and body part with hover details; outcomes; a sortable per-image table. Light and dark mode.
  - Open it locally after `git pull`; GitHub shows HTML files as code.
- **Published snapshot** ("ModelDerm × Fitzpatrick17k study snapshot", private until shared): made from the Data artifact type. It shows the core results only (headline figures, the four accuracy charts, outcomes, the image table), and every figure links back to the attached data file. The data comes from `python "Claude outputs/study_analysis.py" dashboard --out <out> --json`, which writes `dashboard_data.json` including the code that produced it.
  - Current snapshot: partial run (159 results), marked as such on the page.
  - To refresh it: rerun the analysis, then ask Claude to upload the new `dashboard_data.json` to the snapshot.
  - Anyone the snapshot is shared with can read the whole attached data file: diagnosis labels and ModelDerm's answers per image, no images or personal data.

## Step 10: Write-up

- Update the README: new categories, study design, how to run steps 1–9, current status.
- Methods: sampling design, how the live service was queried (pacing, retries, the throttling guard, re-saved retries), category mapping, **AI-derived context labels (body part, quality, framing), drafted blind to diagnosis and not human-verified**, duplicate detection, label map.
- Findings to highlight: ModelDerm serves several model versions at once (assigned per upload); ModelDerm's inability to name most parasitic infestations (tungiasis, myiasis, larva migrans, lice), and how often it calls them warts, cysts or normal skin.
- Limitations: ModelDerm **throttled** the study after about 150 uploads in an hour (refusals reported as `ERROR_INVALID_CONTENTS`), so the run was spread over several slower sessions; any images still refused at the end are listed; body-part and quality labels are AI-derived and unverified; exact duplicates and Fitzpatrick rating conflicts in the source data; small V–VI pools for acne and tumors, disease mix differing by skin type, label noise (`label_suspect`), possible overlap with ModelDerm's training data, and no clinical ground truth beyond dataset labels.

---

## New files

| Path | Contents |
|---|---|
| `PLAN.md` | this plan |
| `out/categories.csv` | label → category, owner, core flag, test-model category |
| `predictions_study_attempts.csv` | every upload attempt with timestamps and outcome (from the next restart) |
| `upload3_reencoded/`, `out/retry_reencoded.csv` | re-saved copies of server-rejected images for the retry check |
| `out/edits.csv`, `upload_edits/`, `predictions_edits.csv`, `evidence_edits/` | edited-image condition test (step 3b; created after the main run) |
| `reports*/edits_scored.csv`, `edits_metrics.csv`, `charts/12…16_*.png` | step 3b results |
| `out/study.csv` | study test set with ground truth |
| `upload3/`, `evidence3/` | study uploads and evidence (git-ignored) |
| `predictions_study.csv`, `predictions_study_scored.csv` | raw and scored results |
| `review/annotations.csv` | final context labels (AI-derived, not human-verified) |
| `label_map.csv` | ModelDerm names → Fitzpatrick labels |
| `review/annotate.html` | local review page for draft-and-check |
| `reports/` | PNG charts, `validation.md` |
