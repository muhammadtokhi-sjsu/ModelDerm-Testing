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
| 3 | Run ModelDerm on the study set | You (runs on your PC) | `predictions_study.csv`, `evidence3/` | ~2.9 h unattended |
| 4 | Context labels (AI-derived) | Claude | `review/annotations.csv` | done (AI-derived, not human-verified) |
| 5 | Label map: ModelDerm names to Fitzpatrick labels | Claude | `label_map.csv` | done (AI-derived, not human-verified) |
| 6 | Scoring with more metrics (Option A) | Claude | `predictions_study_scored.csv` | — |
| 7 | Pass/fail gates (Option C) | Claude | `reports/validation.md` | — |
| 8 | PNG charts (Option 1) | Claude | `reports/*.png` | — |
| 9 | Interactive dashboard (Option 3) | Claude | private dashboard link | — |
| 10 | Write-up and README update | Team / Claude | README, report | — |

Steps 3 and 4 can run at the same time. Step 4 only needs the images, not ModelDerm's results.

---

## Open decisions (defaults used in this plan)

| Decision | Default assumed here |
|---|---|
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

**Status (2026-11-29):** done. 44 labels in the four categories, 70 in None of the above. Borderline labels were decided in favour of **category coherence over group size**: only dermatofibroma moved (into Skin tumors), and the reason for each decision is in `notes`.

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

**Rules for duplicates and suspect labels:**
- Images with `duplicate_of` set are **left out of accuracy and fairness numbers** (each photo counts once). They are used only for a consistency check: does ModelDerm give the same result for the same photo?
- Images in a `patient_group` are not independent; note this when reading confidence intervals.
- Report results **with and without** `label_suspect` ≠ `no`. Leave the six skin-type-conflict images out of skin-type comparisons.
- Results broken down by body part or image quality rest on AI-derived labels, and are reported as such.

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

## Step 8: PNG charts (Option 1)

A new `report` command writes `reports/*.png`. Charts include error bars.

- accuracy by skin-type group, by category, and by category × skin type
- accuracy by body part, resolution band, dermatologist-confirmed vs unreviewed
- confusion matrix of malignant / benign / non-neoplastic
- rejection rate by group
- calibration plot (confidence vs accuracy)
- per-label accuracy within each category

Needs `matplotlib` on your PC (`python -m pip install matplotlib`).

## Step 9: Interactive dashboard (Option 3)

A private dashboard with filters for category, skin type, body part, resolution and review status. Charts and a per-image table (prediction, ground truth, hit/miss, confidence) update together. It includes **no images**, to respect the licence. The per-image table refers to test IDs, which you can look up in `evidence3/` locally. You can share it with your instructor or team when ready. It's refreshed after each run.

## Step 10: Write-up

- Update the README: new categories, study design, how to run steps 1–9, current status.
- Methods: sampling design, category mapping, **AI-derived context labels (body part, quality, framing), drafted blind to diagnosis and not human-verified**, duplicate detection, label map.
- Findings to highlight: ModelDerm's inability to name most parasitic infestations (tungiasis, myiasis, larva migrans, lice), and how often it calls them warts, cysts or normal skin.
- Limitations: body-part and quality labels are AI-derived and unverified; exact duplicates and Fitzpatrick rating conflicts in the source data; small V–VI pools for acne and tumors, disease mix differing by skin type, label noise (`label_suspect`), possible overlap with ModelDerm's training data, and no clinical ground truth beyond dataset labels.

---

## New files

| Path | Contents |
|---|---|
| `PLAN.md` | this plan |
| `out/categories.csv` | label → category, owner |
| `out/study.csv` | study test set with ground truth |
| `upload3/`, `evidence3/` | study uploads and evidence (git-ignored) |
| `predictions_study.csv`, `predictions_study_scored.csv` | raw and scored results |
| `review/annotations.csv` | final context labels (AI-derived, not human-verified) |
| `label_map.csv` | ModelDerm names → Fitzpatrick labels |
| `review/annotate.html` | local review page for draft-and-check |
| `reports/` | PNG charts, `validation.md` |
