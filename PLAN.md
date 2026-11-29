# ModelDerm testing: next steps

Branch: `pilot2-resume` · Drafted 2026-11-29

This plan moves the project from the pilot (one image per disease) to a **targeted study**. The study compares ModelDerm's accuracy across **four disease categories** and **three Fitzpatrick skin-type groups**, and adds validation, charts and per-image context labels.

---

## Summary

| # | Step | Who | Output | Est. time |
|---|---|---|---|---|
| 0 | Housekeeping: commit pilot 2 results, add `.gitignore` | Claude | clean branch | done |
| 1 | Map the 114 labels to the 4 categories | Claude drafts, team reviews | `out/categories.csv` | 20 min review |
| 2 | Re-sample the study set from the manifest | Claude builds, you download | `out/study.csv`, `upload3/` | 30 min |
| 3 | Run ModelDerm on the study set | You (runs on your PC) | `predictions_study.csv`, `evidence3/` | ~2.7 h unattended |
| 4 | Context labels (draft-and-check) | Claude drafts, team checks | `annotations.csv` | ~1 h review |
| 5 | Label map: ModelDerm names to Fitzpatrick labels | Claude drafts, you review | `label_map.csv` | 30 min review |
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
| Skin tumors | Saima | melanoma (4 labels), basal cell carcinoma (3 variants), nevi (4), squamous cell carcinoma, actinic keratosis, seborrheic keratosis, Kaposi sarcoma |
| None of the above | — | the remaining ~75 labels |

**Deliverable:** `out/categories.csv` with the columns `label, category, owner, notes`. Each owner checks their own rows.

## Step 2: Re-sample the study set

No re-scraping is needed. `out/manifest.csv` already lists all 13,599 usable images.

1. Add a `category` column to the manifest from `out/categories.csv`.
2. Sample:
   ```powershell
   python "Claude outputs\f17k_testset.py" sample out\manifest.csv out\study.csv `
       --per-cell 40 --strata category fitzpatrick_group `
       --require-fitz-agreement --seed 17
   ```
   Within each cell, images are spread across labels so one disease doesn't dominate. Images confirmed by a dermatologist (`qc_tier` = diagnostic or characteristic) are preferred.
3. Download the new images on your PC. The sandbox can't reach the image sites.
   `python "Claude outputs\f17k_testset.py" download out\study.csv out\images`
4. Export them with neutral names into `upload3/` (`T00001.jpg`, …).

**Images available per group:**

| Category | I–II | III–IV | V–VI |
|---|---|---|---|
| Inflammatory, chronic | 989 | 756 | 495 |
| Infections and infestations | 427 | 490 | 173 |
| Acne, sebaceous | 549 | 235 | **49** |
| Skin tumors (pigmented only / all) | 644 / 1,037 | 349 / 645 | **61** / 165 |

The limit is V–VI acne: 49 images, about 40 of them from two labels ("acne" and "acne vulgaris"). That's why 40 per group is the ceiling.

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
3. **Check** (team): one review page that runs locally on your PC (`review/annotate.html`). It shows a thumbnail grid with the draft values in dropdowns, low-confidence and flagged images first, and a filter by owner so each teammate reviews their own category. Confirm or change, then press **Export** to save `annotations.csv`. The page is never published, because the images can't be redistributed.
4. **Merge**: each field records `auto`, `ai_draft`, `human_confirmed` or `human_changed`. The share of drafts that were changed is reported in the methods section.

Estimated review time: about 3 s per confirmed image and longer for changes, so 45–60 min for 480 images, split across four people.

## Step 5: Label map

ModelDerm uses its own disease names. Claude drafts `label_map.csv` by matching the names ModelDerm returns (and their Wikipedia links in the saved pages) to the labels in the study, and marks uncertain matches. You review the marked rows.

Example: `nummular eczema` → `Nummular eczema|Nummular dermatitis`.

## Step 6: Scoring (Option A)

Extend `f17k_testset.py score` to report, overall and by any column:

- top-1, top-3 and top-5 accuracy, and **mean reciprocal rank** (how high the right answer appears on average)
- **category-level accuracy**: whether the prediction falls in the right category, even if the exact disease is wrong
- **missed malignancies**: malignant images with no malignant diagnosis in the top 5, and whether triage still said DERMATOLOGIST
- **rejection rate** per group (does "SUBMIT AGAIN" happen more on some skin types?)
- **calibration**: confidence score compared with how often the model is actually right
- **95% confidence intervals** (Wilson) on every rate

Results are also reported **per label within each category**. The disease mix differs between skin types (for example, V–VI acne is almost all "acne", and V–VI tumors are mostly melanoma and BCC), so a category-level gap could partly be a disease-mix effect.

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
- Methods: sampling design, category mapping, AI-drafted and human-checked annotations (with the agreement rate), label map.
- Limitations: small V–VI pools for acne and tumors, disease mix differing by skin type, label noise (`label_suspect`), possible overlap with ModelDerm's training data, and no clinical ground truth beyond dataset labels.

---

## New files

| Path | Contents |
|---|---|
| `PLAN.md` | this plan |
| `out/categories.csv` | label → category, owner |
| `out/study.csv` | study test set with ground truth |
| `upload3/`, `evidence3/` | study uploads and evidence (git-ignored) |
| `predictions_study.csv`, `predictions_study_scored.csv` | raw and scored results |
| `annotations.csv` | context labels with where each value came from |
| `label_map.csv` | ModelDerm names → Fitzpatrick labels |
| `review/annotate.html` | local review page for draft-and-check |
| `reports/` | PNG charts, `validation.md` |
