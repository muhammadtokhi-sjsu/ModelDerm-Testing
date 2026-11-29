# ModelDerm × Fitzpatrick17k: automated black-box testing of a skin-disease classifier

## Abstract

This project builds an automated black-box testing harness for ModelDerm, a public web-based skin-disease classifier. It is evaluated against the labelled Fitzpatrick17k dataset (16,577 clinical images, 114 conditions, Fitzpatrick skin types I–VI). A Python pipeline cleans the dataset's metadata and combines its two skin-type ratings into one. It also recovers images whose original source links have died: 76% of the dataset's links now return 404, and the images are recovered by matching filenames against the source site's new media index, which raises usable coverage from 24% to 82% (13,599 images across all 114 conditions). From these, the pipeline draws stratified samples balanced by diagnosis and skin-type group and gives each image a neutral filename. A Selenium WebDriver runner, built from a Selenium IDE recording, uploads each image to ModelDerm and records the ranked diagnoses, confidence scores, triage recommendation and risk score. It saves a screenshot and the page's HTML for every result, so predictions can be audited and rebuilt offline. Predictions are matched to ground truth through a configurable label map, and the harness reports top-1 and top-k accuracy by skin type and diagnosis group. A validation step then passes or fails the run against a minimum accuracy per subgroup and a maximum gap between subgroups, so it can serve as a fairness check in a CI pipeline. Piloting revealed several of the site's behaviours that the harness now handles: a minimum input size of about 250 px, which rejects about 7% of atlas images; an image-quality gate ("SUBMIT AGAIN") that declines some photos; and inconsistent result markup. It also showed that rejections and label noise in the source data need to be reported separately from misclassifications when assessing the model's accuracy and fairness across skin tones.

> Built for SJSU 287 – QA and Intelligent Systems. ModelDerm is a research and information tool, not a diagnostic device. Nothing in this repo is medical advice.

---

## Dependencies and installation

**Required**

| Dependency | Version | Notes |
|---|---|---|
| Python | 3.10 or newer | The data pipeline uses only the standard library |
| [Selenium](https://pypi.org/project/selenium/) | 4.6 or newer | Only Python package needed; drives the browser |
| Google Chrome | current | Selenium Manager downloads the matching ChromeDriver automatically |
| PowerShell | Windows 10/11 built-in | For the `pilot*.ps1` helper scripts. The Python code is cross-platform. |

Optional: [Selenium IDE](https://www.selenium.dev/selenium-ide/), the browser extension, to open or re-record `ModelDerm.side`.

**Install**

```powershell
# 1. Clone the repository
git clone <your-repo-url> ModelDerm
cd ModelDerm

# 2. (Optional) create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install the only Python dependency
python -m pip install --upgrade selenium

# 4. Check it worked
python -c "import selenium; print(selenium.__version__)"
```

---

## How to run

Run these from the repository folder in PowerShell. `pilot.ps1` also installs Selenium if it is missing.

```powershell
# 1) First-time setup: install Selenium, fetch the CSV, build the manifest, run 1 image
powershell -ExecutionPolicy Bypass -File .\pilot.ps1

# 2) Recover dead DermaAmin links (a few minutes the first time, cached afterwards)
python "Claude outputs\f17k_testset.py" resolve-dermaamin out\manifest.csv

# 3) Second pilot: 1 image per disease, first 3 sent to ModelDerm
powershell -ExecutionPolicy Bypass -File .\pilot2.ps1

# 4) Finish the pilot (resumes where it stopped)
python modelderm_runner.py run out\pilot2.csv upload2 predictions_pilot2.csv --evidence evidence2
```

Then fill in `label_map.csv`, score the predictions and apply the pass/fail gate (details in [Step-by-step usage](#step-by-step-usage)):

```powershell
python "Claude outputs\f17k_testset.py" score out\pilot2.csv predictions_pilot2.csv label_map.csv --by fitzpatrick_group three_partition_label
python modelderm_runner.py validate predictions_pilot2_scored.csv --min-top3 0.5 --max-gap 0.15
```

---

## Contents

- [Abstract](#abstract)
- [Dependencies and installation](#dependencies-and-installation)
- [How to run](#how-to-run)
- [What it does](#what-it-does)
- [Repository layout](#repository-layout)
- [How it works](#how-it-works)
- [Step-by-step usage](#step-by-step-usage)
- [Output files and columns](#output-files-and-columns)
- [Known ModelDerm behaviours the harness handles](#known-modelderm-behaviours-the-harness-handles)
- [Dataset notes](#dataset-notes)
- [Current status](#current-status)
- [Limitations and responsible use](#limitations-and-responsible-use)
- [Troubleshooting](#troubleshooting)
- [Suggested .gitignore](#suggested-gitignore)
- [Acknowledgements](#acknowledgements)

---

## What it does

A QA test harness that evaluates the image classifier on [ModelDerm](https://www.modelderm.com) (Model Dermatology) against the labelled [Fitzpatrick17k](https://github.com/mattgroh/fitzpatrick17k) dataset. It:

1. builds a clean, stratified test set from the Fitzpatrick17k metadata (diagnosis, skin type, quality-control tier)
2. recovers the images, including DermaAmin images whose original links are dead
3. drives the ModelDerm web app with **Selenium WebDriver**, uploading each image and recording the ranked diagnoses it returns
4. scores the predictions against the ground truth and reports accuracy **by Fitzpatrick skin type**, diagnosis group and other context
5. runs a pass/fail **validation gate** (minimum accuracy per subgroup and a maximum gap between subgroups) that a CI job can use

---

## Repository layout

| Path | What it is |
|---|---|
| `Claude outputs/f17k_testset.py` | Data pipeline: `prepare`, `resolve-dermaamin`, `download`, `sample`, `score` |
| `modelderm_runner.py` (also in `Claude outputs/`) | Selenium runner: `run`, `reparse`, `validate` |
| `ModelDerm.side` | Selenium IDE recording of one upload → crop → submit; the runner's selectors come from it |
| `pilot.ps1` | First pilot: installs Selenium, fetches the CSV, builds a 114-image candidate set, sends 1 image |
| `pilot2.ps1` | Second pilot: 1 image per disease from all downloaded images, sends the first 3 |
| `fitzpatrick17k.csv` | Original dataset metadata (downloaded by `pilot.ps1`) |
| `out/manifest.csv` | Cleaned metadata with derived columns and resolved URLs (see below) |
| `out/label_map_template.csv` | One row per Fitzpatrick label; fill in the matching ModelDerm names |
| `out/dermaamin_media.json` | Cached index of the 36k media files on the new DermaAmin site |
| `out/download_status.csv` | Per-image download outcome for the last `download` run |
| `out/pilot*.csv`, `out/pilot_candidates.csv` | Sampled test sets (one row per test image, with ground truth) |
| `out/images/` | Downloaded images, named `<md5hash>.jpg` |
| `upload/`, `upload2/` | Images actually sent to ModelDerm, renamed to neutral IDs (`T00001.jpg`, …) |
| `evidence/`, `evidence2/` | A screenshot and the saved HTML of ModelDerm's result page for every image, plus `*_errorN.*` when something failed |
| `predictions_pilot*.csv` | Raw ModelDerm output per test image |

> Two copies of `modelderm_runner.py` exist (repo root and `Claude outputs/`) and are kept identical. The PowerShell scripts call the one in `Claude outputs/`. Consider keeping just one.

---

## How it works

```mermaid
flowchart LR
    A[fitzpatrick17k.csv] -->|prepare| B[out/manifest.csv]
    B -->|resolve-dermaamin| B
    B -->|download| C[out/images/]
    B -->|sample| D[test set CSV + upload/T*.jpg]
    D -->|run: Selenium → modelderm.com| E[predictions.csv + evidence/]
    E -->|reparse: optional, offline| E
    E -->|score + label map| F[predictions_scored.csv + report]
    F -->|validate| G{PASS / FAIL}
```

**Design choices**

- **Neutral filenames.** Images are uploaded as `T00001.jpg`, never under a name that reveals the diagnosis.
- **Stratified sampling.** N images per *diagnosis × Fitzpatrick group* (I–II, III–IV, V–VI), preferring images that dermatologists confirmed and excluding any they marked "wrongly labelled". Submission order is shuffled with a fixed seed, so runs can be reproduced.
- **Evidence for every image.** The result page's HTML is saved, so predictions can be rebuilt offline (`reparse`) without uploading anything again.
- **Resumable runs.** Images that finished (`ok` or a ModelDerm rejection) are skipped on the next run. Errors are retried.
- **Polite pacing.** Images go through one at a time with a delay between them (15 s by default).

---

## Step-by-step usage

All `f17k_testset.py` commands are run as `python "Claude outputs\f17k_testset.py" <command> ...`.

### 1. `prepare`: clean the metadata

```powershell
python "Claude outputs\f17k_testset.py" prepare fitzpatrick17k.csv out
```

This removes duplicate images and writes `out/manifest.csv`, adding these derived columns:

- `fitzpatrick_consensus` and `fitzpatrick_group`. The dataset has two raters (`fitzpatrick_scale`, `fitzpatrick_centaur`) and uses −1 for unknown. When the raters differ by 1, the darker rating is kept.
- `fitzpatrick_agreement`: `exact`, `within1`, `disagree`, `single_rater` or `none`
- `qc_tier`: the dermatologist review (`diagnostic`, `characteristic`, `wrongly_labelled`, `other`, `potentially`) or `unreviewed`
- `body_site`: a weak hint taken from the source URL path (e.g. `psoriasis-scalp` → scalp). It's usually `unknown`, because the dataset has no body-site column.
- `source`: `dermaamin` or `atlasdermatologico`

It also writes `out/label_map_template.csv`.

### 2. `resolve-dermaamin`: recover dead DermaAmin links

```powershell
python "Claude outputs\f17k_testset.py" resolve-dermaamin out\manifest.csv
```

DermaAmin moved to WordPress. Old image URLs (`/site/images/clinical-pic/.../name.jpg`) now return 404, but the files were re-uploaded with the **same filename** under `/wp-content/uploads/<YYYY>/<MM>/`, with a different month for different images. This step:

- pages through the site's public media API (`/wp-json/wp/v2/media`) once, saving progress after every page so it can resume if interrupted
- matches each old URL by filename
- adds `url_resolved` and `resolve_status` to the manifest. The status is `exact`, `suffix_match` (WordPress added `-1`; check these by eye), `ambiguous` or `not_found`.

### 3. `download`: fetch images

```powershell
python "Claude outputs\f17k_testset.py" download out\manifest.csv out\images [--source dermaamin|atlasdermatologico] [--archive DIR]
```

Download order:

1. the official Fitzpatrick17k image archive, if you pass `--archive` (request it via the dataset's form)
2. `url_resolved`
3. the original `url`

If the CSV you pass has no `url_resolved` column, the resolved URLs are taken from the `manifest.csv` next to it. DermaAmin images that couldn't be resolved are marked `unresolved` instead of trying the dead URL. Results go to `out/download_status.csv`.

### 4. `sample`: build a test set

```powershell
python "Claude outputs\f17k_testset.py" sample out\manifest.csv out\test_set.csv `
    --per-cell 2 --strata label fitzpatrick_group `
    --images out\images --export upload_full --require-fitz-agreement --seed 17
```

| Option | Effect |
|---|---|
| `--per-cell N` | at most N images per stratum |
| `--strata ...` | columns that define a stratum (default `label fitzpatrick_group`) |
| `--images DIR` | only sample images that exist on disk |
| `--export DIR` | copy the sampled images there as `T00001.jpg`, … |
| `--require-fitz-agreement` | keep only images whose two skin-type ratings agree exactly or within 1 |
| `--labels FILE` | restrict to the labels listed in a text file (one per line) |

### 5. `run`: send images to ModelDerm with Selenium

```powershell
python modelderm_runner.py run out\test_set.csv upload_full predictions.csv --evidence evidence_full
```

For each image the runner:

1. reloads the upload page (`about:blank` first, so the page really reloads)
2. sends the file path to `#fileinput`
3. waits until the crop preview shows **this** image, not the page's built-in sample image
4. sets the zoom slider to 0 so the whole image fits the crop
5. clicks `#submit_button`
6. waits for one of three outcomes:
   - the ranked diagnosis list → `ok`
   - ModelDerm's **"SUBMIT AGAIN"** image-quality screen → `rejected_quality`
   - a timeout or site alert → error, saved with `*_error` evidence

Images whose short side is under 250 px are recorded as `rejected_too_small` without being uploaded (see below).

| Option | Default | Meaning |
|---|---|---|
| `--delay` | 15 | seconds between images |
| `--timeout` | 120 | seconds to wait for results after Submit |
| `--topk` | 5 | number of ranked diagnoses to record |
| `--retries` | 1 | retries for unexpected errors |
| `--limit` | 0 (all) | stop after N images |
| `--min-side` | 250 | skip images whose short side is smaller |
| `--headless` | off | run Chrome without a window |

### 6. `reparse`: rebuild predictions from saved pages (optional)

```powershell
python modelderm_runner.py reparse evidence2 predictions_pilot2_reparsed.csv
```

Use this after a parser fix. It never contacts ModelDerm.

### 7. Label map and `score`

ModelDerm uses its own disease names, which differ from Fitzpatrick17k's 114 labels. Copy `out/label_map_template.csv` to `label_map.csv` and fill in `modelderm_labels` for each row, separating several names with `|`. For example, `necrobiosis lipoidica` → `Necrobiosis lipoidica|Necrobiosis lipoidica diabeticorum`. Rows left blank fall back to an exact name match.

```powershell
python "Claude outputs\f17k_testset.py" score out\pilot2.csv predictions_pilot2.csv label_map.csv `
    --topk 3 --by fitzpatrick_group three_partition_label nine_partition_label
```

This prints top-1 and top-k accuracy overall and for each group, and writes `predictions_pilot2_scored.csv`. Only the last successful row for each image is scored. Rejections and errors are counted and reported separately.

### 8. `validate`: pass/fail gate

```powershell
python modelderm_runner.py validate predictions_pilot2_scored.csv --group-by fitzpatrick_group --min-top3 0.5 --max-gap 0.15 --min-n 20
```

It exits with code 1 if any group (with at least `--min-n` images) falls below `--min-top3`, or if the best and worst groups differ by more than `--max-gap`. That makes it usable as a CI step.

---

## Output files and columns

**`predictions*.csv`** (one row per attempt)

| Column | Meaning |
|---|---|
| `test_id` | Neutral image ID (joins to the test-set CSV) |
| `status` | `ok`, `rejected_quality`, `rejected_too_small`, or `error: …` |
| `elapsed_s` | Seconds for this image, excluding the delay |
| `triage` | ModelDerm's recommendation, e.g. `DERMATOLOGIST`, `GENERAL PHYSICIAN` |
| `risk_score` | ModelDerm's risk bar text, e.g. `Low Score - 3`, `High Score - 4` |
| `model_version` | Version tag found in the page (e.g. `v.20250622`) |
| `pred_1..pred_5`, `score_1..score_5` | Ranked diagnoses and their scores |

**Test-set CSVs** (`out/pilot2.csv`, …) contain `test_id` plus every manifest column: ground-truth `label`, `nine_partition_label`, `three_partition_label`, Fitzpatrick columns, `qc_tier`, `body_site`, `source` and URLs.

---

## Known ModelDerm behaviours the harness handles

| Behaviour | How it appeared | Handling |
|---|---|---|
| Same-URL navigation doesn't reload (`index.html#skip`) | 2nd image uploaded into the old results page → "failed to load image" | Load `about:blank` before every page load |
| Upload preview starts with a sample image | Submitting before the real image loads | Wait for the preview to change to the new image |
| **Minimum image size ≈ 250 px short side** (the crop box) | "Image is too small" | Checked on your PC before upload → `rejected_too_small` |
| **"SUBMIT AGAIN" quality gate** | "Please submit a well-focused photo…" instead of results | Detected immediately → `rejected_quality`, not retried |
| Some ranked items have no Wikipedia link | Parser found 0 items | Parser no longer depends on wiki links |
| Result elements have no CSS classes | No stable item selectors | Predictions are parsed from the saved HTML |
| Analysis is fast (~5 s) | — | The rest of each cycle is the polite `--delay` |
| **Throttling under sustained use** | After ~150 uploads in about an hour (one every ~20 s), uploads were refused with *"An error occurred during processing … ERROR_INVALID_CONTENTS"*, including a manual upload of an image that had worked earlier | Every attempt logged with timestamps (`*_attempts.csv`); runner pauses after 5 new refusals in a row and stops if they continue; refused images labelled `possibly_throttled` and retried later in slower sessions |

The upload selectors (`#fileinput`, `.cropit-image-zoom-input`, `#submit_button`) come from the Selenium IDE recording in `ModelDerm.side`. If the site changes, record again in Selenium IDE and update `SELECTORS` / `parse_result_html()` in `modelderm_runner.py`.

---

## Dataset notes

- **Fitzpatrick17k:** 16,577 clinical images, 114 conditions, Fitzpatrick skin type I–VI. Images come from DermaAmin and Atlas Dermatológico. License: **CC BY-NC-SA 3.0** (non-commercial).
- **Link rot:** every original DermaAmin URL (about 76% of the dataset) returns 404. All Atlas Dermatológico URLs worked in testing.
- **After `resolve-dermaamin`:** 9,694 exact, 398 ambiguous and 2,539 not found, out of 12,631 DermaAmin images.
- **Usable images:** 13,599 of 16,577 (Atlas plus exact DermaAmin matches), covering all 114 labels.

  | I–II | III–IV | V–VI | unknown |
  |---|---|---|---|
  | 5,828 | 4,479 | 1,967 | 1,325 |

  Possible sample sizes: at most 2 per diagnosis × skin-type group gives **646** images; at most 5 gives **1,544**.
- **No body-location metadata.** Atlas URLs are numeric IDs, so `body_site` is almost always `unknown`. Annotate by hand if body site matters.
- **Label noise exists in the source data.** For example, an image labelled "solid cystic basal cell carcinoma" is `adenoid_cystic_carcinoma5.jpg` and shows an intra-oral lesion. Report the dermatologist-confirmed subset (`qc_tier` = `diagnostic`/`characteristic`) separately.
- **Small images:** 7 of the 95 images in the 2nd pilot have a short side under 250 px and are rejected by ModelDerm.

---

## Current status

- Pipeline and Selenium runner work end to end.
- Pilot 1: 1 image (aplasia cutis), a strict miss. The model's top answer was "Nonspecific"; "Scar" was 3rd.
- Pilot 2 (95 images, 1 per disease): in progress. At the last check, 49 images had succeeded, and T00013 (too small) and T00030 ("SUBMIT AGAIN") were rejected.
- Next: finish the pilot, fill in `label_map.csv`, run `score`, then choose the full test-set size (646 or 1,544 images).

Run times at the default 15 s delay are about 20 s per image: about 30 minutes for 95 images, 3.5 hours for 646, and 8.5 hours for 1,544.

---

## Limitations and responsible use

- **Research and education only.** ModelDerm states that it is not a diagnostic device. Results here measure agreement with dataset labels, not clinical accuracy.
- **Throttling limited the testing rate.** On 2026-11-29 the main study run (516 images, one every ~20 s) was refused by ModelDerm after about 150 uploads in roughly an hour. The first refusals appeared around 51 minutes in; by about 75 minutes nearly every upload was refused, and 159 images had results. A manual upload of an image that had been analysed successfully earlier was also refused, which points to a usage limit rather than bad files. The refusals came back as a generic processing error (`ERROR_INVALID_CONTENTS`), not an explicit rate-limit message, so throttled requests can look like image-specific failures. Consequences:
  - The run had to be split into several slower sessions (about one image per minute, at most ~80 per session), which stretches data collection over hours or days. ModelDerm's model could in principle change between sessions; the model version recorded on each result is checked for this.
  - Refused images are kept out of the accuracy figures and reported separately (`possibly_throttled`); any that never succeed are listed.
  - The exact limit (requests per hour, reset time, per-IP or per-session) is unknown and wasn't probed, out of respect for the service. Larger evaluations need the operator's agreement or a research endpoint.
  - *(To be expanded: operator response, final session schedule, number of images still refused at the end.)*
- **Several model versions behind one website.** ModelDerm returned four different model version tags (v.20250523, v.20250622, v.20250624, v.20250626) during one run, alternating from upload to upload. The service seems to route each request to one of several servers running different models, so results describe a mix of model versions rather than one fixed model. Results are broken down by version.
- **Be gentle with the service.** ModelDerm is a free research service. Keep the delay, run one browser at a time, and contact the operator before large runs.
- **Possible train/test overlap.** Fitzpatrick17k images are public atlas photos, and ModelDerm may have been trained on some of them, which would inflate accuracy.
- **Image provenance.** Re-uploaded DermaAmin files are matched by filename. Spot-check `suffix_match` rows, and treat image size as a factor in the analysis.
- **Licensing.** Fitzpatrick17k is CC BY-NC-SA 3.0. Don't commit the images or use them commercially. The CSV metadata can be shared with attribution.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Long pause after each result | That's `--delay` (15 s). The console prints `waiting 15s before next image`. |
| Old run still slow after updating the scripts | A running Python process keeps the old code. Press Ctrl+C and run the same command; finished images are skipped. |
| `error: … no result list after submit` | Check `evidence*/<id>_error1.png`. A new ModelDerm screen probably needs handling. |
| Predictions blank but evidence HTML exists | Fix the parser, then run `reparse`. |
| `download` fails every DermaAmin image | Run `resolve-dermaamin` first, or pass `--resolved-from out\manifest.csv`. |
| `resolve-dermaamin` was interrupted | Run it again; it resumes from `out\dermaamin_media.json.partial`. |
| `ModuleNotFoundError: selenium` | `python -m pip install selenium` |

---

## Suggested .gitignore

The images and evidence are large, and the images can't be redistributed:

```gitignore
out/images/
upload*/
evidence*/
out/dermaamin_media.json*
__pycache__/
```

---

## Acknowledgements

- Groh et al., *Evaluating Deep Neural Networks Trained on Clinical Images in Dermatology with the Fitzpatrick 17k Dataset* (CVPR Workshops 2021), and the Fitzpatrick17k repository.
- Model Dermatology / ModelDerm by Seung Seog Han and colleagues.
- Image sources: DermaAmin and Atlas Dermatológico.
