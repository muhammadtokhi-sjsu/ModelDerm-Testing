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

## Group guide (start here)

Everything a group member needs: getting the project, viewing the results, re-running the analysis, running ModelDerm, and pushing changes. All work happens on the **`pilot2-resume`** branch until the study is finished. Don't push to `main`.

Commands below are for **PowerShell on Windows**, run from the project folder (the folder containing `README.md`). On macOS/Linux use `python3` and forward slashes, and run `.ps1` steps as the individual `python` commands shown next to them.

### 1. Get the project

**Install once:** [Git](https://git-scm.com/downloads), Python 3.10+ (tick *Add python.exe to PATH*), and Google Chrome. Then:

```powershell
python -m pip install --upgrade selenium matplotlib
```

Selenium is only needed to send images to ModelDerm; matplotlib only for the charts. The analysis scripts otherwise use the standard library.

**First time (clone):**

```powershell
git clone https://github.com/muhammadtokhi-sjsu/ModelDerm-Testing.git
cd ModelDerm-Testing
git switch pilot2-resume
```

The clone is several hundred MB because the study images are tracked (team decision, see *Limitations*), so give it a few minutes.

**Already cloned (get the latest):**

```powershell
git fetch origin
git switch pilot2-resume        # only needed if you're on another branch
git pull                        # brings in everyone's pushed changes
```

**Check you're up to date:**

```powershell
git branch --show-current       # should print pilot2-resume
git status                      # "Your branch is up to date with 'origin/pilot2-resume'"
git log --oneline -5            # latest commits, newest first
```

> Git for Windows converts line endings automatically (`core.autocrlf=true`). Leave that setting alone, or every file will look changed.

### 2. View the results (nothing to run)

| What | Where | How to open |
|---|---|---|
| **Summary tables:** accuracy overall and by category, skin type, body part, resolution, model version; rejections; missed malignancies; calibration; duplicate consistency | `reports_partial/summary.md` | Click it on GitHub (renders as formatted tables), or open in VS Code and press `Ctrl+Shift+V` |
| **Pass/fail verdict** (step 7) | `reports_partial/validation.md` | Same as above |
| **Charts** (11 PNGs with an index) | `reports_partial/charts/README.md` | Click it on GitHub to see every chart with its caption; the PNGs are in the same folder |
| **Interactive dashboard:** filters, hover details, sortable image table | `reports_partial/dashboard.html` | After `git pull`, double-click the file or run `start reports_partial\dashboard.html`. GitHub shows HTML as code, so it must be opened from your own copy |
| **Per-image results** | `reports_partial/scored_images.csv` | Excel or any spreadsheet |
| **Published snapshot** (shareable page, core results) | Ask Muhammad to share the link | Private until shared; opens in the browser |

`reports_partial/` holds results from the **incomplete** run and is stamped *PARTIAL RUN* everywhere: use it to check the analysis, not to quote numbers. When the run is complete, the same files appear in **`reports/`**, and those are the final results.

### 3. Re-run the analysis (no uploads to ModelDerm)

This is safe to do at any time: it only reads the study files and rewrites the report folder.

**One command for everything (steps 6–9):**

```powershell
powershell -ExecutionPolicy Bypass -File .\run_report.ps1 -Out reports_partial   # while the run is incomplete
powershell -ExecutionPolicy Bypass -File .\run_report.ps1                        # final results -> reports\
```

It runs, in order: `score` → `validate` → `report` → `dashboard`, installs matplotlib if it's missing, and prints the validation verdict at the end. A **FAIL** verdict is a result, not an error.

**Or run each step yourself.** All four live in `Claude outputs\study_analysis.py` and share `--out` (the report folder, default `reports`):

```powershell
python "Claude outputs\study_analysis.py" score     --out reports_partial
python "Claude outputs\study_analysis.py" validate  --out reports_partial
python "Claude outputs\study_analysis.py" report    --out reports_partial
python "Claude outputs\study_analysis.py" dashboard --out reports_partial
```

| Command | Option | Default | What it does |
|---|---|---|---|
| `score` (step 6) | `--out` | `reports` | Folder for `scored_images.csv`, `metrics.csv`, `consistency.csv`, `summary.md` |
| | `--predictions` | `predictions_study.csv` | ModelDerm results file to score |
| | `--root` | the project folder | Only needed if you run the script from elsewhere |
| `validate` (step 7) | `--out` | `reports` | Folder with `metrics.csv`; writes `validation.md` there |
| | `--metric` | `top3` | `top1`, `top3`, `top5`, `strict_top1`, `strict_top3`, `category_top1`, `category_top3` |
| | `--min-acc` | `0.5` | Minimum accuracy per skin-type group (0.5 = 50%) |
| | `--max-gap` | `0.15` | Maximum gap between best and worst skin-type group (0.15 = 15 points) |
| | `--min-n` | `20` | Groups smaller than this are reported, not gated |
| | `--scope` | `core` | `core` (test-model labels) or `supplementary` |
| | `--view` | `all` | `all`, or `clean` to leave out suspect labels |
| | `--max-missed-malignant` | off | e.g. `0.1` to fail if over 10% of malignant images get no malignant answer |
| `report` (step 8) | `--out` | `reports` | Writes the PNGs and `charts/README.md` to `<out>/charts/` |
| | `--dpi` | `200` | Image resolution |
| `dashboard` (step 9) | `--out` | `reports` | Writes `<out>/dashboard.html` |
| | `--json` | off | Also writes `dashboard_data.json`, used to refresh the published snapshot |

Examples: `validate --out reports_partial --metric strict_top3` checks the rules with specific disease names only; `validate --out reports_partial --view clean` leaves out suspect labels. `validate` exits with code 1 on FAIL, so it can run as a CI step.

### 4. Send images to ModelDerm (coordinate first)

The study run (step 3) and the edited-image test (step 3b) upload images to ModelDerm, a free research service that **throttled us after about 150 uploads in an hour**. So:

- **Only one person runs uploads at a time.** Say so in the group chat before you start and when you stop. Two people running at once doubles the load and creates conflicting results files.
- **Pull first** (`git pull`) so you continue from everyone's latest results.
- **Check the service will accept you:** upload `upload3\T00157.jpg` by hand at modelderm.com. If you get the *"An error occurred during processing … ERROR_INVALID_CONTENTS"* alert, the limit is still active: try again later. Don't work around it with another network, browser or account.
- **Run in small, slow sessions** (about 80 images, roughly 1.5 hours):

```powershell
python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3 --delay 60 --limit 80
```

A Chrome window opens and works by itself; leave it alone. Finished images are skipped, so the same command simply continues where the last session stopped. Ctrl+C stops it safely.

| Option | Default | What it does |
|---|---|---|
| `--delay` | `15` | Seconds between images. Use `60` for the study |
| `--limit` | `0` (all) | Stop after this many images in this session |
| `--timeout` | `120` | Seconds to wait for a result after Submit |
| `--retries` | `1` | Extra tries for an image that errors |
| `--min-side` | `250` | Skip images whose short side is smaller (ModelDerm refuses them) |
| `--breaker` | `5` | Pause if this many new images in a row are refused (possible throttling); `0` turns it off |
| `--breaker-pause` | `600` | Seconds to pause when that happens; if refusals continue after the pause, the run stops |
| `--evidence` | `evidence` | Folder for the screenshot and saved page of every result |
| `--headless` | off | Run Chrome without a window |

Every attempt is logged with timestamps in `predictions_study_attempts.csv`. Images refused earlier are retried at the end of each session.

**When the session ends, share the results straight away** so the next person continues from them:

```powershell
git pull
git add predictions_study.csv predictions_study_attempts.csv evidence3
git commit -m "Study run: session <your name>, images up to T00xxx"
git push
```

Then run `run_report.ps1 -Out reports_partial` and push the refreshed reports (see 5).

**Retry for images still refused at the very end** (plain-JPEG copies; only after the main run is finished):

```powershell
python modelderm_runner.py run out\retry_reencoded.csv upload3_reencoded predictions_study.csv --evidence evidence3 --delay 60
```

**Edited-image test (step 3b), only after the main run is complete** (needs Pillow: `python -m pip install pillow`):

```powershell
# 1. rebuild the results so the generator can pick base images from the full run
powershell -ExecutionPolicy Bypass -File .\run_report.ps1
# 2. make the edited copies (about 40 bases x 6 versions = 240 images in upload_edits\)
python "Claude outputs\f17k_testset.py" edits --scored reports\scored_images.csv --with-original
# 3. upload them in sessions, like the main run (same rules: one person at a time, check T00157 first)
python modelderm_runner.py run out\edits.csv upload_edits predictions_edits.csv --evidence evidence_edits --delay 60 --limit 80
```

| `edits` option | Default | What it does |
|---|---|---|
| `--scored` | `reports_partial/scored_images.csv` | Step 6 output used to pick bases. Use `reports\scored_images.csv` after the main run |
| `--per-category` | `10` | Bases per category |
| `--with-original` | off | Also upload an unchanged copy of each base (recommended: same-session baseline) |
| `--out`, `--export` | `out/edits.csv`, `upload_edits` | Where the list and images go |
| `--images`, `--study`, `--seed`, `--force` | `upload3`, `out/study.csv`, `17`, off | Study images, study list, random seed, overwrite an existing `upload_edits` |

After each session, commit `predictions_edits.csv`, `predictions_edits_attempts.csv` and `evidence_edits` the same way as the main run. `run_report.ps1` then includes the step 3b table in `summary.md` and chart 12 automatically.

### 5. Push your changes

**Every time:**

```powershell
git pull                                    # 1. get others' changes first
git status                                  # 2. see what you changed
git add <files you changed>                 # 3. stage them (or a folder, e.g. git add reports_partial)
git commit -m "Short description of what you did"
git push                                    # 4. publish to GitHub
```

- **What to commit:** code and documentation changes; report folders after re-running `run_report.ps1`; `predictions_study.csv`, its attempts log and `evidence3\` at the end of an upload session.
- **What not to do:** don't edit `predictions_study.csv`, `out\study.csv`, `review\annotations.csv` or `label_map.csv` by hand without telling the group (the analysis depends on them); don't commit while an upload run is still writing its files; don't push to `main`.
- **Commit messages** say what changed and why, e.g. `Re-run report after session 3 (240 images)`.

**If `git push` is rejected** ("Updates were rejected because the remote contains work that you do not have"): someone pushed first. Run `git pull`, then `git push` again.

**If `git pull` reports a merge conflict:**
- In a **generated file** (anything under `reports_partial\` or `reports\`): take either version, re-run `run_report.ps1`, then commit. The files are rebuilt from the data anyway:
  ```powershell
  git checkout --theirs reports_partial
  powershell -ExecutionPolicy Bypass -File .\run_report.ps1 -Out reports_partial
  git add reports_partial
  git commit -m "Merge and regenerate reports"
  git push
  ```
- In **`predictions_study.csv`**: two people ran uploads at once. Don't resolve it by guessing; tell the group, as both sets of results need keeping.
- In **code or `PLAN.md`**: open the file, keep the right lines between the `<<<<<<<` / `=======` / `>>>>>>>` markers, delete the markers, then `git add <file>`, `git commit` and `git push`.

**Bigger changes (optional):** work on your own branch and open a pull request into `pilot2-resume`, so the group can review first:

```powershell
git switch -c <yourname>-<change>           # e.g. likhita-new-chart
# ... edit, then git add / git commit as usual ...
git push -u origin <yourname>-<change>
```

Then on GitHub: *Compare & pull request*, base `pilot2-resume`. `pilot2-resume` is merged into `main` once, when the study is complete.

### 6. Quick reference

| I want to… | Command |
|---|---|
| Get the latest version | `git pull` |
| See the current results | Open `reports_partial\summary.md`, `charts\README.md` or `dashboard.html` |
| Rebuild all results | `powershell -ExecutionPolicy Bypass -File .\run_report.ps1 -Out reports_partial` |
| Check the rules with strict scoring | `python "Claude outputs\study_analysis.py" validate --out reports_partial --metric strict_top3` |
| Make the step 3b edited images (after the main run) | `python "Claude outputs\f17k_testset.py" edits --scored reports\scored_images.csv --with-original` |
| Run an upload session (after telling the group) | `python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3 --delay 60 --limit 80` |
| Share my changes | `git pull`, `git add …`, `git commit -m "…"`, `git push` |
| See the full plan and decisions | `PLAN.md` |

---

## Pilot commands (history)

How the two pilots were run, kept for reference. For the current study, use the [Group guide](#group-guide-start-here). `pilot.ps1` also installs Selenium if it is missing.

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
- [Group guide (start here)](#group-guide-start-here)
- [Pilot commands (history)](#pilot-commands-history)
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
| `PLAN.md` | **The study plan**: decisions, every step's status, and how each part works |
| `Claude outputs/study_analysis.py` | Analysis for steps 6–9: `score`, `validate`, `report`, `dashboard` |
| `Claude outputs/dashboard_template.html` | Template for the interactive dashboard |
| `run_report.ps1` | Runs steps 6–9 in one go (`-Out reports_partial` while the run is incomplete) |
| `study_prep.ps1` | Downloads the study candidates and builds the final study set (step 2, done) |
| `out/categories.csv` | The 114 dataset labels → four test-model categories, with the core flag |
| `out/study.csv`, `upload3/` | The study set: 516 images, 43 per category × skin-type group, with ground truth |
| `out/study_candidates.csv`, `out/study_dropped.csv` | Ranked candidates and the ones skipped (too small / not downloaded) |
| `predictions_study.csv`, `predictions_study_attempts.csv`, `evidence3/` | Study run: ModelDerm results, every attempt with timestamps, saved result pages |
| `label_map.csv` | ModelDerm names that count as correct for each label (AI-derived; generic answers listed separately) |
| `review/annotations.csv` | Body part, resolution, quality, duplicates and suspect labels per image (AI-derived) |
| `review/annotate.html` + scripts | Optional human check of the annotations (not used) |
| `upload3_reencoded/`, `out/retry_reencoded.csv` | Plain-JPEG copies of refused images, for a final retry |
| `reports_partial/` | Results from the incomplete run (testing only): summary, validation, charts, dashboard |
| `reports/` | Final results, once the run is complete |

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

*Updated 2026-11-29. Full detail per step is in `PLAN.md`.*

- **Done:** pilots 1–2; four-category study set (516 images); AI-derived context labels and label map; analysis, pass/fail rules, charts and dashboard (steps 6–9), all tested on partial data.
- **In progress:** the study run (step 3). 159 of 516 images have results; it was paused when ModelDerm throttled uploads and continues in slower sessions (Group guide, section 4).
- **Next:** finish the run, run the edited-image test (step 3b), run `run_report.ps1` for the final results in `reports/`, write up (step 10), and open a pull request into `main`.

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
| `ModuleNotFoundError: matplotlib` | `python -m pip install matplotlib` (`run_report.ps1` does this for you) |
| *"running scripts is disabled on this system"* | Start `.ps1` files as `powershell -ExecutionPolicy Bypass -File .\name.ps1` |
| `python` is not recognized | Reinstall Python with *Add python.exe to PATH* ticked, or use `py` instead of `python` |
| Uploads all fail with *ERROR_INVALID_CONTENTS* | ModelDerm is throttling. Stop, wait, and check by uploading `upload3\T00157.jpg` by hand before resuming |
| `git push` rejected | Someone pushed first: `git pull`, then `git push` |
| Every file shows as modified in `git status` | Line-ending setting changed: run `git config core.autocrlf true` |
| `dashboard.html` shows code on GitHub | Open it from your own copy after `git pull` (double-click, or `start reports_partial\dashboard.html`) |

---

## Suggested .gitignore

**Team decision (2026-11-29): images, uploads and evidence stay tracked** so every group member gets them from GitHub; the repository's `.gitignore` only ignores Python caches. Keep the repository private or at least non-commercial (Fitzpatrick17k is CC BY-NC-SA 3.0). If it ever becomes public, ignore these instead:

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
