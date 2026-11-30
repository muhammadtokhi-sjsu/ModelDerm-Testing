# ModelDerm × Fitzpatrick17k: automated black-box testing of a skin-disease classifier

## Abstract

This project builds an automated black-box testing harness for **ModelDerm**, a public web-based skin-disease classifier, and uses it to run a targeted study with the labelled **Fitzpatrick17k** dataset (16,577 clinical images, 114 conditions, Fitzpatrick skin types I–VI). The study compares ModelDerm's accuracy across **four test-model disease categories** (inflammatory chronic, infections and infestations, acne/sebaceous, pigmented tumors) and **three skin-type groups** (I–II, III–IV, V–VI). It uses 516 images, 43 per category × skin-type group, and adds **240 edited copies** of 40 correctly classified images to test sensitivity to blur, lighting and framing.

A Python pipeline does the data work:
- cleans the dataset's metadata and merges its two skin-type ratings into one;
- recovers images whose source links have died. 76% of the links now return 404; matching filenames against the source site's new media index raises usable coverage from 24% to 82% (13,599 images);
- draws stratified, label-balanced samples and gives each image a neutral filename.

A Selenium WebDriver runner uploads each image to modelderm.com. It records the ranked diagnoses, confidence scores, triage advice, risk score and model version, and saves a screenshot and the page's HTML as evidence for every result.

The analysis then:
- matches ModelDerm's answers to ground truth through a label map;
- reports top-1/3/5 accuracy, mean reciprocal rank, category-level accuracy, missed malignancies, calibration and rejection rates, all with 95% Wilson intervals, broken down by category, skin type, body part, resolution and model version;
- applies pass/fail fairness gates that a CI pipeline can use;
- produces charts and an interactive dashboard.

The study surfaced several ModelDerm behaviours worth knowing about:
- a minimum input size of about 250 px;
- an image-quality gate ("SUBMIT AGAIN");
- **usage throttling** after about 150 uploads an hour, reported as a generic error;
- **four model versions served behind one website**, alternating from one upload to the next;
- an apparent inability to name most parasitic infestations.

> Built for SJSU 287 – QA and Intelligent Systems. ModelDerm is a research and information tool, not a diagnostic device. Nothing in this repo is medical advice.

## Contents

1. [Study design and decisions](#study-design-and-decisions)
2. [Dependencies and installation](#dependencies-and-installation)
3. [Group guide: view, re-run, upload, push](#group-guide-view-re-run-upload-push)
4. [Reproduce the whole study](#reproduce-the-whole-study)
5. [Command reference](#command-reference)
6. [How results are scored](#how-results-are-scored)
7. [Edited-image test (step 3b)](#edited-image-test-step-3b)
8. [Outputs](#outputs)
9. [Known ModelDerm behaviours](#known-modelderm-behaviours)
10. [Dataset notes](#dataset-notes)
11. [Current status](#current-status)
12. [Limitations and responsible use](#limitations-and-responsible-use)
13. [Troubleshooting](#troubleshooting)
14. [Repository layout](#repository-layout)
15. [Acknowledgements](#acknowledgements)

`PLAN.md` has the full step-by-step plan (steps 0–10), with the reasoning and status of each step.

---

## Study design and decisions

The design follows the team's **test model**: a disease-category diagram (one owner per category) and an image-context diagram (skin tone, body part, resolution, sharpness, lighting, framing). These decisions were agreed on 2026-11-29.

| Topic | Decision |
|---|---|
| Categories | Each of the 114 labels maps to one category, based on the **ground-truth label** and never the image (`out/categories.csv`). Borderline labels: category coherence over group size. 44 labels fall in the four categories; 70 are "none of the above" and are not sampled. |
| Owners | Inflammatory, chronic: Likhita · Infections and infestations: Conlyn · Acne, sebaceous: Muhammad · Skin tumors: Saima |
| Sample size | 43 per category × skin-type group: **516 images**. Unknown skin type excluded. Images under 250 px excluded (that behaviour is documented by pilot 2). |
| Main results | **Core labels only** (`core = yes`, the labels that match the test model). The other study labels are reported as **supplementary**. All 516 images are uploaded either way. |
| Infections | The test model's examples (warts, shingles, ringworm) aren't in Fitzpatrick17k, so the category is **Infections and infestations**. All nine of its labels are core. ModelDerm's failure on infestations is reported as a key finding, not filtered out. |
| Tumors | Core = **Tumors, pigmented**: 4 melanoma, 3 basal cell carcinoma and 4 nevus labels. SCC, actinic and seborrheic keratosis, Kaposi sarcoma and dermatofibroma are supplementary. |
| Skin tone | Fitzpatrick I–II / III–IV / V–VI (V–VI is the under-represented group) |
| Body part | All 10 values: face, scalp, torso, arms & legs, hands & feet, skin folds, genital/groin, oral/lips/mucosa, generalized, unclear (close-up) |
| Resolution | Existing data only. **Below minimum:** under 250 px, from pilot 2 (7 of 95 images, all refused). **Exactly minimum:** 250–300 px short side (33 study images). **Adequate:** over 300 px (483). |
| Sharpness, lighting, framing | `valid` by default for atlas photos. These conditions are tested with **edited copies** of 40 study images (step 3b). |
| Context labels and label map | **AI-derived** (Claude; body part drafted blind to diagnosis) and **not human-verified**. This is recorded in the files and must be stated in the write-up. |
| Scoring | **Generic answers count as correct** (e.g. "Skin Cancer" for melanoma). A **strict** score using specific names only is reported alongside. |
| Throttling | Respected, never circumvented: slower sessions, one person at a time, operator contacted. Documented as a limitation. |
| Images in git | Images, uploads and evidence are **tracked**, so the whole group gets them from GitHub. Keep the repository private or non-commercial (CC BY-NC-SA 3.0). |

**Core images per group** (exact duplicate copies removed; 380 core and 136 supplementary in total):

| Test-model category | I–II | III–IV | V–VI |
|---|---|---|---|
| Inflammatory, chronic | 20 | 20 | 21 |
| Infections and infestations | 42 | 40 | 42 |
| Acne, sebaceous | 33 | 31 | 37 |
| Tumors, pigmented | 31 | 32 | **20** |

Groups are uneven (20–42 images), so read gaps against their confidence intervals rather than as raw differences.

---

## Dependencies and installation

| Dependency | Version | Used for |
|---|---|---|
| [Git](https://git-scm.com/downloads) | any recent | Getting and sharing the project |
| Python | **3.10 or newer** | Everything. The pipeline and scoring use only the standard library. |
| [Selenium](https://pypi.org/project/selenium/) | 4.6 or newer | `modelderm_runner.py run` (uploads to ModelDerm) |
| [matplotlib](https://pypi.org/project/matplotlib/) | any recent | `study_analysis.py report` (PNG charts) |
| [Pillow](https://pypi.org/project/pillow/) | any recent | `f17k_testset.py edits` (step 3b edited images) |
| Google Chrome | current | The runner's browser. Selenium Manager (built into Selenium ≥ 4.6) downloads the matching ChromeDriver automatically. |
| PowerShell | Windows 10/11 built-in | The `.ps1` helper scripts. The Python code itself runs on any OS. |
| Internet access | — | Dataset CSV and images (GitHub, DermaAmin, Atlas Dermatológico) and modelderm.com |

Optional:
- the [Selenium IDE](https://www.selenium.dev/selenium-ide/) browser extension, to open or re-record `ModelDerm.side`;
- VS Code (`Ctrl+Shift+V` previews the `.md` reports);
- Chrome or Edge to open `dashboard.html` and `review/annotate.html` locally.

**Install** (PowerShell, from the project folder):

```powershell
python -m venv .venv                       # optional: a virtual environment
.\.venv\Scripts\Activate.ps1               # (macOS/Linux: source .venv/bin/activate)
python -m pip install --upgrade pip
python -m pip install --upgrade "selenium>=4.6" matplotlib pillow
python -c "import selenium, matplotlib, PIL; print(selenium.__version__, matplotlib.__version__, PIL.__version__)"
```

During installation, tick *Add python.exe to PATH*. If `python` isn't recognised, use `py`. On macOS/Linux, use `python3` and forward slashes, and run each `.ps1` script as the `python` commands it contains (they are listed below).

> The one-off duplicate scan (step 4) also used numpy with Pillow. It isn't a script in this repo and isn't needed to reproduce the results: its output is committed (see [AI-derived inputs](#d-ai-derived-inputs-committed-one-off)).

---

## Group guide: view, re-run, upload, push

All work happens on the **`pilot2-resume`** branch, currently the repository's default, until the study is finished. Don't push to `main`. Run the commands in PowerShell from the folder that contains `README.md`.

### 1. Get the project

```powershell
# first time
git clone https://github.com/muhammadtokhi-sjsu/ModelDerm-Testing.git
cd ModelDerm-Testing
git switch pilot2-resume

# afterwards: get the latest
git fetch origin
git switch pilot2-resume
git pull

# check
git branch --show-current        # pilot2-resume
git status                       # "Your branch is up to date with 'origin/pilot2-resume'"
git log --oneline -5
```

The clone is several hundred MB because the images are tracked. Git for Windows converts line endings (`core.autocrlf=true`); leave that setting on, or every file will show as changed.

### 2. View the results (nothing to run)

| What | Where | How to open |
|---|---|---|
| **Summary tables**: accuracy overall and by category, skin type, body part, resolution and model version; rejections; missed malignancies; calibration; duplicate consistency; step 3b | `reports/summary.md` | Click it on GitHub, or open it in VS Code and press `Ctrl+Shift+V` |
| **Pass/fail verdict** | `reports/validation.md` | Same |
| **Charts** (16 PNGs with captions) | `reports/charts/README.md` | Click it on GitHub |
| **Interactive dashboard**: filters, hover details, sortable image table | `reports/dashboard.html` | Open from your own copy (`start reports\dashboard.html`); GitHub shows HTML as code |
| **Per-image results** | `reports/scored_images.csv`, `reports/edits_scored.csv` | Excel |
| **Published snapshot**: shareable page with the core results | Ask Muhammad for the link | Browser; private until shared |

`reports_partial/` holds the earlier 159-image test run, which was kept so the group could check the analysis. It is stamped *PARTIAL RUN*: don't quote its numbers.

### 3. Re-run the analysis (no uploads)

This only reads the study files and rewrites the report folder, so it is safe at any time:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_report.ps1          # -> reports\
```

It runs `score` → `validate` → `report` → `dashboard`, installs matplotlib if it's missing, and prints the verdict. A **FAIL** verdict is a result, not a crash. To try other rules, for example strict names only, run:

```powershell
python "Claude outputs\study_analysis.py" validate --metric strict_top3
```

All the options are in the [Command reference](#command-reference).

### 4. Upload to ModelDerm (coordinate first)

ModelDerm **throttled us after about 150 uploads in an hour**. Before any upload session:

1. **One person at a time.** Say so in the group chat when you start and when you stop.
2. **`git pull` first**, so you continue from the latest results.
3. **Check that the service accepts uploads:** upload `upload3\T00157.jpg` by hand at modelderm.com. If you get *"An error occurred during processing … ERROR_INVALID_CONTENTS"*, try again later. Don't work around the limit with another network, browser or account.
4. **Run small, slow sessions:** `--delay 60 --limit 80`, about 1.5 h each, with a break of a few hours between sessions.

```powershell
# main study (complete)
python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3 --delay 60 --limit 80
# step 3b edited images
python modelderm_runner.py run out\edits.csv upload_edits predictions_edits.csv --evidence evidence_edits --delay 60 --limit 80
```

A Chrome window opens and works by itself; leave it alone. Finished images are skipped, so the same command continues where the last session stopped. Ctrl+C stops it safely. The runner pauses after 5 new refusals in a row and stops if they continue.

**After each session, share the results straight away:**

```powershell
git pull
git add predictions_edits.csv predictions_edits_attempts.csv evidence_edits      # or the predictions_study* files and evidence3
git commit -m "Step 3b: session <name>, images up to E00xxx"
git push
```

### 5. Push your changes

```powershell
git pull                         # 1. get others' changes first
git status                       # 2. see what changed
git add <files>                  # 3. e.g. git add reports
git commit -m "What changed and why"
git push                         # 4. publish
```

- **Commit:** code and docs; `reports/` after re-running `run_report.ps1`; predictions, attempts logs and evidence after an upload session.
- **Don't:**
  - hand-edit `predictions_*.csv`, `out\study.csv`, `out\edits.csv`, `review\annotations.csv` or `label_map.csv` without telling the group;
  - commit while an upload session is still writing;
  - push to `main`.
- **Push rejected** ("remote contains work that you do not have"): run `git pull`, then `git push` again.
- **Merge conflicts:**
  - **Generated report file:** take either version, regenerate, then commit:
    ```powershell
    git checkout --theirs reports
    powershell -ExecutionPolicy Bypass -File .\run_report.ps1
    git add reports
    git commit -m "Merge and regenerate reports"
    git push
    ```
  - **`predictions_*.csv`:** two people uploaded at once. Tell the group; both sets of results need keeping.
  - **Code or docs:** keep the right lines between `<<<<<<<` / `=======` / `>>>>>>>`, delete the markers, then `git add`, `git commit` and `git push`.
- **Bigger changes:** branch off and open a pull request into `pilot2-resume`:
  ```powershell
  git switch -c <name>-<change>
  # edit, then git add / git commit as usual
  git push -u origin <name>-<change>
  ```
  On GitHub, choose *Compare & pull request* with base `pilot2-resume`. When the study is finished, `pilot2-resume` is merged into `main` and `main` becomes the default branch again.

---

## Reproduce the whole study

These steps rebuild everything from scratch in the order it was originally done. **Most outputs are already committed**, so a group member normally only needs [Group guide §3](#3-re-run-the-analysis-no-uploads).

Run every command from the project folder. `f17k_testset.py` and `study_analysis.py` live in `Claude outputs\`.

```mermaid
flowchart LR
    A[fitzpatrick17k.csv] -->|prepare| B[out/manifest.csv]
    B -->|resolve-dermaamin| B
    B -->|sample + categories.csv| C[out/study_candidates.csv]
    C -->|download + finalize| D[out/study.csv + upload3/]
    D -->|run: Selenium to modelderm.com| E[predictions_study.csv + evidence3/]
    D -.->|AI-derived, one-off| F[review/annotations.csv + label_map.csv]
    E & F -->|score| G[reports/scored_images.csv]
    G -->|edits| H[out/edits.csv + upload_edits/]
    H -->|run| I[predictions_edits.csv + evidence_edits/]
    G & I -->|run_report.ps1: score, validate, report, dashboard| J[reports/]
```

### A. Metadata and first pilot

```powershell
powershell -ExecutionPolicy Bypass -File .\pilot.ps1
```

This installs Selenium, downloads `fitzpatrick17k.csv`, builds the manifest, draws one candidate per label, downloads those images, and sends 1 image to ModelDerm. The equivalent commands:

```powershell
Invoke-WebRequest "https://raw.githubusercontent.com/mattgroh/fitzpatrick17k/refs/heads/main/fitzpatrick17k.csv" -OutFile fitzpatrick17k.csv
python "Claude outputs\f17k_testset.py" prepare fitzpatrick17k.csv out
python "Claude outputs\f17k_testset.py" sample out\manifest.csv out\pilot_candidates.csv --per-cell 1 --strata label
python "Claude outputs\f17k_testset.py" download out\pilot_candidates.csv out\images
python "Claude outputs\f17k_testset.py" sample out\manifest.csv out\pilot.csv --per-cell 1 --strata label --images out\images --export upload
python "Claude outputs\modelderm_runner.py" run out\pilot.csv upload predictions_pilot.csv --limit 1 --evidence evidence
```

### B. Recover dead DermaAmin links, then the second pilot

```powershell
python "Claude outputs\f17k_testset.py" resolve-dermaamin out\manifest.csv     # a few minutes; cached and resumable
powershell -ExecutionPolicy Bypass -File .\pilot2.ps1                           # 1 image per label -> upload2\, sends the first 3
python modelderm_runner.py run out\pilot2.csv upload2 predictions_pilot2.csv --evidence evidence2    # finish pilot 2
```

`pilot2.ps1` runs `sample out\manifest.csv out\pilot2.csv --per-cell 1 --strata label --images out\images --export upload2`, then the runner with `--limit 3`. Pilot 2 gives the *below minimum* resolution evidence (7 of 95 images under 250 px). It was scored with the original commands, which are kept for reference:

```powershell
python "Claude outputs\f17k_testset.py" score out\pilot2.csv predictions_pilot2.csv label_map.csv --by fitzpatrick_group three_partition_label
python modelderm_runner.py validate predictions_pilot2_scored.csv --min-top3 0.5 --max-gap 0.15
```

### C. Categories, study candidates, download and finalize (steps 1–2)

`out/categories.csv` (label → category, owner, core flag, test-model category) is a committed, AI-assisted table that the team checked. Then:

```powershell
python "Claude outputs\f17k_testset.py" sample out\manifest.csv out\study_candidates.csv `
    --categories out\categories.csv --strata category fitzpatrick_group `
    --per-cell 43 --reserve 20 --balance label `
    --usable-only --require-fitz-agreement --exclude-unknown-fitz --seed 17
powershell -ExecutionPolicy Bypass -File .\study_prep.ps1
```

**`sample`** ranks up to 63 candidates per group (43 plus 20 reserve), 738 in total.
- Labels take turns within each group, so one common disease can't fill it.
- Dermatologist-confirmed images come first.
- It leaves out unresolved DermaAmin images, images whose two skin-type ratings disagree by more than 1, unrated images and images marked "wrongly labelled".

**`study_prep.ps1`** runs two commands:

```powershell
python "Claude outputs\f17k_testset.py" download out\study_candidates.csv out\images
python "Claude outputs\f17k_testset.py" finalize out\study_candidates.csv out\images out\study.csv --per-cell 43 --export upload3
```

`finalize` keeps the first 43 candidates per group that downloaded and are at least 250 px on the short side. It adds `img_w`, `img_h` and `resolution`, shuffles the order, assigns `T00001…`, copies the images to `upload3\`, and logs the skipped candidates to `out\study_dropped.csv`. The original result was 516 images with all 12 groups full: 691 downloaded and 51 skipped (39 too small, 12 not downloaded).

Note: `study.csv`'s `resolution` column used the earlier 400 px cut. The analysis uses the 300 px bands in `review/annotations.csv`, and `--near-max` now defaults to 300.

> Re-downloading today may not give exactly the same images, because the source sites change. The committed `out/study.csv` and `upload3/` are the study's reference set.

### D. AI-derived inputs (committed, one-off)

These were produced by Claude during the study, not by a script. They are committed as data and the analysis reads them as they are:

| File | What it holds | How it was made |
|---|---|---|
| `review/annotations.csv` | Body part, confidence, framing exceptions (`collage`, `distant`, `not_clinical`), `label_suspect`, `duplicate_of`, `patient_group`, and resolution band per image | Contact sheets showing test IDs only (blind to diagnosis); the duplicate scan used an image-similarity check plus a visual check. `annotation_method` = "AI-derived (Claude, blind to diagnosis); not human-verified" |
| `label_map.csv` | For each study label, the ModelDerm names that count as correct (`modelderm_labels`), the generic ones listed separately (`generic_matches`), and `specific_name_seen_in_output` | Built from the names and Wikipedia links in the saved result pages. `mapping_method` = "AI-derived (Claude); not human-verified" |

An optional human check exists but wasn't used. To run it, open `review/annotate.html` and export one file per person to `review/annotations_<name>.csv`, then run `python review/merge_annotations.py`. That rewrites `annotations.csv` and prints the agreement rate. After editing the drafts, rebuild the page with `python review/build_review_page.py`.

### E. Main study run (step 3)

Repeat the session command from [Group guide §4](#4-upload-to-modelderm-coordinate-first) until every image has a final outcome:

```powershell
python modelderm_runner.py run out\study.csv upload3 predictions_study.csv --evidence evidence3 --delay 60 --limit 80
```

Commit after each session. If images are still refused at the very end, re-saved plain-JPEG copies can be tried once. First list those images in `out\retry_reencoded.csv` and put their copies in `upload3_reencoded\`. In this study it wasn't needed, because every image eventually got a final outcome.

```powershell
python modelderm_runner.py run out\retry_reencoded.csv upload3_reencoded predictions_study.csv --evidence evidence3 --delay 60
```

### F. Score, make the edited images, upload them (steps 6 and 3b)

```powershell
python "Claude outputs\study_analysis.py" score                                         # reports\scored_images.csv from the full run
python "Claude outputs\f17k_testset.py" edits --scored reports\scored_images.csv --with-original
python modelderm_runner.py run out\edits.csv upload_edits predictions_edits.csv --evidence evidence_edits --delay 60 --limit 80   # about 3 sessions
```

`edits` picks 40 bases (10 per core category, all top-1 correct in this study) and writes 240 images, `E00001…`, to `upload_edits\`. It is deterministic (`--seed 17`) and refuses to overwrite `upload_edits\` without `--force`. **Don't regenerate it once uploads have started.**

### G. Final reports (steps 6–9)

```powershell
powershell -ExecutionPolicy Bypass -File .\run_report.ps1
```

This runs these four commands, which can also be run one by one:

```powershell
python "Claude outputs\study_analysis.py" score       # also picks up out\edits.csv + predictions_edits.csv
python "Claude outputs\study_analysis.py" validate    # exit code 1 = FAIL
python "Claude outputs\study_analysis.py" report      # 16 PNGs
python "Claude outputs\study_analysis.py" dashboard   # dashboard.html
```

Run this **after** step 3b, so the step 3b tables, charts 12–16 and the dashboard's step 3b section are included. Then commit `reports/`.

### H. Refresh the published snapshot (step 9)

```powershell
python "Claude outputs\study_analysis.py" dashboard --json
```

This writes `reports\dashboard_data.json` (main study) and, once step 3b has results, `reports\dashboard_edits_data.json` (edited images, with the changes vs the unchanged copy), each including the code that produced it. Ask Claude to upload them to the snapshot artifact. The current snapshot of the complete run is *ModelDerm × Fitzpatrick17k study results*. Anyone the snapshot is shared with can read the attached data file: labels and ModelDerm's answers per image, with no images or personal data.

---

## Command reference

Run `-h` on any command for its built-in help, e.g. `python "Claude outputs\f17k_testset.py" sample -h`.

### `Claude outputs/f17k_testset.py` (data pipeline)

| Command | Arguments | Options (default) | What it does |
|---|---|---|---|
| `prepare` | `csv out` | — | Removes duplicate rows. Writes `out/manifest.csv` with `fitzpatrick_consensus`/`_group` (when the raters differ by 1, the darker rating is kept; −1 = unknown), `fitzpatrick_agreement`, `qc_tier`, `body_site` (weak URL hint) and `source`, plus `label_map_template.csv` |
| `resolve-dermaamin` | `manifest` | `--out`, `--cache out/dermaamin_media.json`, `--delay` | Pages through DermaAmin's WordPress media API once (resumable) and matches old URLs by filename. Adds `url_resolved` and `resolve_status` (`exact`, `suffix_match`, `ambiguous`, `not_found`) |
| `download` | `manifest images` | `--archive DIR`, `--source dermaamin\|atlasdermatologico`, `--resolved-from`, `--delay` | Tries the official archive (if given), then `url_resolved`, then `url`. Unresolved DermaAmin images are marked `unresolved`. Writes `out/download_status.csv` |
| `sample` | `manifest out` | `--per-cell` · `--strata label fitzpatrick_group` · `--images` · `--export` · `--labels FILE` · `--require-fitz-agreement` · `--usable-only` · `--exclude-unknown-fitz` · `--categories` · `--keep-none` · `--balance COL` · `--reserve N` · `--seed 17` | Stratified sample. `--categories` joins `categories.csv` (drops "none of the above" unless `--keep-none`); `--balance label` rotates labels within a group; `--reserve` adds ranked spares; `--export` copies images as `T00001.jpg …` |
| `finalize` | `candidates images out` | `--per-cell` (required) · `--min-side 250` · `--near-max 300` · `--export` · `--force` · `--seed` | Keeps the first N downloaded candidates per group that meet the size limit; adds `img_w`, `img_h`, `resolution`; writes `<out>_dropped.csv` |
| `edits` | — | `--scored reports_partial/scored_images.csv` (**pass `reports\scored_images.csv`**) · `--study out/study.csv` · `--images upload3` · `--out out/edits.csv` · `--export upload_edits` · `--per-category 10` · `--with-original` · `--force` · `--seed 17` | Step 3b generator ([details](#edited-image-test-step-3b)) |
| `score` | `test_set predictions label_map` | `--topk`, `--by COLS` | Original pilot scorer (kept for pilot 2) |

### `modelderm_runner.py` (Selenium runner)

Identical copies are kept in the root and in `Claude outputs/`. The `.ps1` scripts call the `Claude outputs/` one.

| Command | Arguments | Options (default) |
|---|---|---|
| `run` | `test_set images predictions` | `--delay 15` (use **60**) · `--limit 0` (= all) · `--timeout 120` · `--topk 5` · `--retries 1` · `--min-side 250` · `--evidence evidence` · `--headless` · `--breaker 5` (0 = off) · `--breaker-pause 600` |
| `reparse` | `evidence predictions` | `--topk`. Rebuilds predictions from saved HTML after a parser fix; never contacts ModelDerm |
| `validate` | `scored` | `--group-by`, `--min-top3`, `--max-gap`, `--min-n`. Original pilot gate |

For each image, `run` does the following:
1. loads `about:blank`, then the upload page (so the page really reloads);
2. sends the file to `#fileinput` and waits until the crop preview shows *this* image;
3. sets the zoom to 0 and clicks `#submit_button`;
4. waits for the ranked list (`ok`), the "SUBMIT AGAIN" screen (`rejected_quality`) or an alert or timeout (saved as `*_errorN` evidence).

Images under `--min-side` are recorded as `rejected_too_small` without being uploaded. Finished images are skipped on restart. Images with earlier server errors go to the end of the queue. Every attempt is appended to `<predictions>_attempts.csv`.

### `Claude outputs/study_analysis.py` (steps 6–9)

All four commands take `--out` (the report folder, default `reports`) and `--root` (the project folder).

| Command | Options (default) | Writes |
|---|---|---|
| `score` | `--predictions predictions_study.csv` · `--edits-csv out/edits.csv` · `--edits-predictions predictions_edits.csv` | `scored_images.csv`, `metrics.csv`, `consistency.csv`, `summary.md`; plus `edits_scored.csv` and `edits_metrics.csv` when step 3b files exist |
| `validate` | `--metric top3` (`top1`, `top5`, `strict_top1`, `strict_top3`, `category_top1`, `category_top3`) · `--min-acc 0.5` · `--max-gap 0.15` · `--min-n 20` · `--scope core\|supplementary` · `--view all\|clean` · `--max-missed-malignant` (off) | `validation.md`; exit code 1 on FAIL |
| `report` | `--dpi 200` | `charts/01…16_*.png` and `charts/README.md` (12–16 only when step 3b results exist) |
| `dashboard` | `--json` | `dashboard.html`; with `--json`, also `dashboard_data.json` |

### PowerShell helpers

| Script | Does |
|---|---|
| `pilot.ps1` | Stage A |
| `pilot2.ps1` | Stage B (second pilot) |
| `study_prep.ps1` | Stage C download + finalize (stops if `upload3\` already exists) |
| `run_report.ps1 [-Out reports]` | Stage G: score → validate (continues on FAIL) → report (installs matplotlib if missing) → dashboard, then prints the verdict |

---

## How results are scored

**Outcome labels.** Each image gets one outcome label, from `predictions_*.csv` plus its attempts log. Only `ok` and `ok_after_server_error` count toward accuracy. Every other outcome is reported as a rate by category and skin type.

| Outcome | Rule |
|---|---|
| `ok` | Got a result |
| `ok_after_server_error` | Server error(s), then a result on a later try (flagged) |
| `rejected_quality` | ModelDerm's "SUBMIT AGAIN" quality gate |
| `rejected_too_small` | Short side under 250 px, not uploaded |
| `server_rejected` | Never succeeded in at least 2 sessions (including a re-saved copy), with no sign of throttling at the time |
| `possibly_throttled` | Server errors inside a burst of refusals, never successfully retried |
| `error_other` | Timeouts and other script or site errors |
| `not_run` | No attempt yet |

A sensitivity line also shows accuracy with server rejections counted as misses.

**Metrics.** Every rate comes with n, k and a 95% Wilson interval:
- top-1, top-3 and top-5 accuracy, and mean reciprocal rank;
- **category accuracy**: the answer is in the right test-model category, even if the disease is wrong;
- **strict** vs generic scoring;
- **missed malignancies**: no malignant answer in the top 5, and whether triage still said DERMATOLOGIST;
- calibration (confidence vs how often the model is right);
- per-label accuracy within each category, because the disease mix differs between skin types.

Breakdowns cover category, skin type, category × skin type, body part (10 values), resolution, dermatologist-confirmed vs unreviewed, and model version.

**Data-quality rules:**
- **Exact copies** (`duplicate_of`, 16 images) count once. They feed a **consistency check** instead: does the same photo get the same answer, and from which model version?
- **Same-patient groups** (`patient_group`, 27 groups, 59 images) aren't independent; keep this in mind when reading the intervals.
- Results are given **with and without** suspect labels (`--view clean`): T00073, T00391, T00195/T00435 and T00315 (a histology slide).
- Three copy pairs have **conflicting Fitzpatrick ratings** (T00062/T00503, T00004/T00438, T00195/T00435). They are left out of skin-type comparisons and reported as label noise.
- Breakdowns by body part and quality rest on **AI-derived** labels and say so.

**Pass/fail gates** (`validate`, core labels, all images, generic top-3):
- **Gated:** top-3 ≥ 50% in every skin-type group with at least 20 images, and a best-to-worst gap ≤ 15 points. The gap row says whether the confidence intervals overlap.
- **Report only** ("meets"/"misses"): gaps within each category, per-category accuracy, groups under 20 images and missed malignancies. Missed malignancies can be made a gate with `--max-missed-malignant 0.1`.

---

## Edited-image test (step 3b)

Atlas photos almost never show the test model's quality conditions, so each condition is applied to **40 base images**. The bases are 10 per core category, spread across skin types, and ModelDerm got each one right in the main run. Bases skip copies, suspect labels, collages, distant shots and "unclear" close-ups; if a category is short, top-3-correct images fill in (`base_criterion`). Each base is uploaded as 6 versions, 240 images in total:

| Edit | Test-model condition | How (strength scales with image size) |
|---|---|---|
| `slight_blur` | Slight blur at threshold | Gaussian blur, radius 0.6% of the short side |
| `blurry` | Blurry | Gaussian blur, radius 2.5% of the short side |
| `dark` | Dark | Brightness × 0.35 |
| `overexposed` | Overexposed | Brightness × 1.9, contrast × 0.85 (highlights clip) |
| `cut_off` | Lesion cut off at edge | Keep the left (or top) 55%, so the image centre lands on the edge; rescaled to the original short side |
| `original_repeat` | Baseline | Unchanged copy uploaded in the same session (`--with-original`), because the base result came from an earlier session and possibly another model version |

Files are named `E00001.jpg …` in shuffled order with metadata stripped. `out/edits.csv` records each file's base, edit, parameters and base result. **Compared with no change.** Every edit is compared with two references that have no augmentation:
- **Original (main run):** each photo's own result in the main study. It is close to 100% by design, because the bases were picked for being right.
- **Unchanged copy:** the same photo uploaded again, unedited, in the same session as the edits. This is the fair baseline: it shares the session and the mix of model versions, and it shows how much answers vary with no change at all.

For each condition, `summary.md` reports:
- **correct (top-1 and top-3)**, with a quality-gate refusal counted as a miss, because the edit stopped ModelDerm from answering;
- the quality-gate rate;
- the **change vs the unchanged copy**, paired per photo (edited copy minus unchanged copy) with a 95% interval: top-1 and top-3 in percentage points, the rank of the correct answer (6 = not in the top 5 or refused), and the confidence ModelDerm gave the correct answer (0 if not listed);
- the original "still correct" table (answered images only, compared with the main run) and the share answered by the same model version as the base.

`edits_metrics.csv` has all of these by category and by skin type too. Strict scoring is included as `strict_correct_top1`.

| Chart | Shows |
|---|---|
| `12_edited_image_test.png` | Top-1, top-3 and quality-gate rate for each condition, with both references and a dashed line at the unchanged copy's top-1 |
| `13_edit_change_vs_unchanged.png` | Change in top-1 and top-3 caused by each edit (pp vs the unchanged copy, left of 0 = worse) |
| `14_edit_rank_confidence.png` | Change in the rank of, and the confidence in, the correct answer |
| `15_edit_by_skin_type.png` | Top-1 under each condition for I–II, III–IV and V–VI |
| `16_edit_by_category.png` | Top-1 under each condition for the four categories |

The dashboard has a matching **Image-condition test** section with the same charts and a per-condition table. It follows the category, skin-type, body-part, resolution and scoring filters, and red marks a change whose interval lies entirely on the worse side.

**Limits:**
- Only 10 bases per category.
- Synthetic edits measure *sensitivity*, not how often a condition occurs in real use.
- `cut_off` can't remove a lesion that fills the frame (e.g. a generalized rash), and its rescaling adds slight softness.

---

## Outputs

### Data files

| File | One row per | Key columns |
|---|---|---|
| `out/manifest.csv` | dataset image | ground truth (`label`, `nine_/three_partition_label`), Fitzpatrick columns, `qc_tier`, `source`, `url`, `url_resolved`, `resolve_status` |
| `out/categories.csv` | label (114) | `category`, `owner`, `core`, `test_model_category`, usable counts per skin-type group, `notes` |
| `out/study.csv` | study image (516) | `test_id`, manifest columns, `category`, `img_w`, `img_h` |
| `out/edits.csv` | edited image (240) | `test_id`, `base_test_id`, `edit`, `edit_params`, `base_criterion`, base result |
| `predictions_*.csv` | attempt | `test_id`, `status`, `elapsed_s`, `triage`, `risk_score`, `model_version`, `pred_1..5`, `score_1..5` |
| `predictions_*_attempts.csv` | attempt | `test_id`, `attempt`, `started_at`, `finished_at`, `outcome`, `message`, `previously_failed` |
| `evidence*/` | result | `<id>.png` and `<id>.html` (result page), `<id>_errorN.*` on failure |

### Reports (`reports/`)

| File | Contents |
|---|---|
| `summary.md` | Readable tables: core results, the suspect-label-free view, rejections, missed malignancies, calibration, consistency, model versions, step 3b (including *Compared with no change*), supplementary labels |
| `validation.md` | PASS/FAIL table for the gated and report-only rules |
| `scored_images.csv` | Per image: outcome, generic/strict/category hit ranks, malignancy check, context fields |
| `metrics.csv` | Every breakdown: scope, view, dimension, group, metric, n, k, value, 95% CI |
| `consistency.csv` | Duplicate photo pairs, and whether both copies got the same answer |
| `edits_scored.csv`, `edits_metrics.csv` | Step 3b per image (with the paired changes vs the unchanged copy, `d_*_vs_unchanged`) and per condition, including the `original_main` reference (also by category and by skin type) |
| `charts/` | `01` accuracy by category · `02` by skin type · `03` category × skin type · `04` generic vs strict · `05` body part · `06` resolution · `07` outcomes · `08` malignant/benign/non-neoplastic confusion · `09` calibration · `10` per label · `11` model version · `12` edited images vs no change · `13` change vs unchanged copy · `14` rank and confidence change · `15` edits by skin type · `16` edits by category. Each chart shows 95% intervals and n; `charts/README.md` captions them all |
| `dashboard.html` | Self-contained interactive page with filters for scope, scoring, label quality, category, skin type, body part and resolution. It has tiles, hover charts, an outcomes view, a step 3b section (each edit vs no change, changes vs the unchanged copy, by skin type and category, per-condition table) and a sortable image table, in light and dark mode. No images are included |
| `dashboard_data.json` | Snapshot data (with `--json`) |

---

## Known ModelDerm behaviours

| Behaviour | How it showed up | Handling |
|---|---|---|
| Same-URL navigation doesn't reload | 2nd image uploaded into the old result page | `about:blank` before every load |
| Upload preview starts with a sample image | Submitting before the real image loads | Wait for the preview to change |
| **Minimum size ≈ 250 px short side** | "Image is too small" | Checked locally → `rejected_too_small`; excluded from the study |
| **"SUBMIT AGAIN" quality gate** | "Please submit a well-focused photo…" | `rejected_quality`, not retried; reported as a rate |
| Result markup has no classes or stable links | Parser found 0 items | Parse the saved HTML; `reparse` rebuilds offline |
| **Throttling** | After ~150 uploads in an hour, generic *ERROR_INVALID_CONTENTS* alerts, including a manual upload of an image that had worked before (T00157) | Attempts log, breaker (`--breaker`/`--breaker-pause`), refused images moved to the end of the queue, slow sessions, `possibly_throttled` label |
| **Several model versions** | v.20250523, v.20250622, v.20250624 and v.20250626, alternating per upload | Version recorded per result; breakdown and chart 11; step 3b same-session baseline |
| **Infestations not recognised** | No specific name ever returned for Lyme disease, myiasis, nematode infection, pediculosis lids, tick bite or tungiasis (also pityriasis rubra pilaris and rhinophyma); answered as warts, cysts or "normal skin" | Kept in all main results as a headline finding (`label_map.csv` → `specific_name_seen_in_output`) |

The selectors (`#fileinput`, `.cropit-image-zoom-input`, `#submit_button`) come from the Selenium IDE recording `ModelDerm.side`. If the site changes, re-record it and update `SELECTORS` / `parse_result_html()` in both copies of `modelderm_runner.py`.

---

## Dataset notes

- **Fitzpatrick17k:** 16,577 images, 114 conditions, skin types I–VI, from DermaAmin and Atlas Dermatológico. License **CC BY-NC-SA 3.0**.
- **Link rot:** every original DermaAmin URL (about 76% of the dataset) returns 404. DermaAmin moved to WordPress, and the same filenames now live under `/wp-content/uploads/<YYYY>/<MM>/`. `resolve-dermaamin` matched 9,694 exactly; 398 were ambiguous and 2,539 not found, out of 12,631. Atlas URLs all worked.
- **Usable images:** 13,599 of 16,577 (I–II 5,828 · III–IV 4,479 · V–VI 1,967 · unknown 1,325), covering all 114 labels.
- **Small V–VI pools:** only 45 usable V–VI acne/sebaceous images (mostly "acne"; no rosacea), and V–VI pigmented tumors are mostly melanoma and BCC. The disease mix therefore differs by skin type.
- **No body-site metadata**, hence the AI-derived body-part labels.
- **Label noise:** suspect labels, exact copies with conflicting skin-type ratings, and a histology slide (see [scoring](#how-results-are-scored)). The dermatologist-confirmed subset (`qc_tier` = diagnostic/characteristic, 104 study images) is reported separately.

---

## Current status

*Updated 2026-11-29. Full detail per step is in `PLAN.md`.*

| Step | Status |
|---|---|
| 0–2 Pilots, categories, study set (516) | Done |
| 3 Main run | **Done:** 479 `ok`, 13 `ok_after_server_error`, 24 `rejected_quality`, none refused at the end |
| 3b Edited-image test | **Uploads done:** 240 sent (217 results, 23 quality-gate refusals). Final tables come from `run_report.ps1` |
| 4–5 Context labels, label map | Done (AI-derived, not human-verified) |
| 6–9 Scoring, gates, charts, dashboard | Built. Final `reports/` is produced by `run_report.ps1` once step 3b finishes |
| 10 Write-up | Next. Also: refresh `specific_name_seen_in_output` and the published snapshot, open a PR `pilot2-resume` → `main`, and switch the default branch back to `main` |

---

## Limitations and responsible use

- **Research and education only.** Results measure agreement with dataset labels, not clinical accuracy.
- **Throttling.** On 2026-11-29, ModelDerm began refusing uploads about 51 minutes into the first session, after about 150 uploads at one every ~20 s; by about 75 minutes nearly every upload was refused. The refusals came back as a generic processing error rather than a rate-limit message, so throttled requests can look like image-specific failures. The rest of the run was spread over slower sessions (about one image a minute, at most 80 per session). The exact limit wasn't probed, out of respect for the service. Larger evaluations need the operator's agreement. *(To be expanded in step 10: operator response, session schedule.)*
- **Mixed model versions.** Four versions answered during the study, assigned per upload. Results describe that mix rather than one fixed model, and they are broken down by version.
- **AI-derived labels.** Body part, framing, duplicates, suspect labels and the label map were produced by Claude and not human-verified. Body part was drafted blind to diagnosis.
- **Small, uneven groups** (20–42 core images per cell) and same-patient clusters make the intervals wide.
- **Step 3b is synthetic** and small (40 bases).
- **Possible train/test overlap.** ModelDerm may have been trained on these public atlas photos, which would inflate accuracy.
- **Image provenance.** Re-uploaded DermaAmin files are matched by filename. Spot-check `suffix_match` rows.
- **Be gentle with the service.** Keep the delay, upload from one browser at a time, and respect refusals.
- **Licensing.** Fitzpatrick17k is CC BY-NC-SA 3.0. By team decision the images are tracked in this repository so the group can share them. Keep it **private, or at least non-commercial, with attribution**, and never use the images commercially. If the repository ever becomes public, stop tracking `out/images/`, `upload*/`, `evidence*/` and `out/dermaamin_media.json*`, and keep only `__pycache__/` ignored as now. The dashboard and snapshot contain no images.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ModuleNotFoundError: selenium` / `matplotlib` / `PIL` | `python -m pip install selenium matplotlib pillow` |
| `python` is not recognized | Reinstall Python with *Add python.exe to PATH*, or use `py` |
| *"running scripts is disabled on this system"* | `powershell -ExecutionPolicy Bypass -File .\name.ps1` |
| All uploads fail with *ERROR_INVALID_CONTENTS* | Throttling: stop, wait a few hours, test `upload3\T00157.jpg` by hand before resuming |
| Runner says the breaker tripped / stopped | Same as above; the same command resumes later |
| Long pause after each result | That's `--delay` |
| Script changes don't take effect | A running Python process keeps the old code: Ctrl+C and rerun |
| `error: … no result list after submit` | Check `evidence*/<id>_error1.png`; a new ModelDerm screen may need handling |
| Predictions blank but evidence HTML exists | Fix the parser, then `reparse` |
| `download` fails every DermaAmin image | Run `resolve-dermaamin` first, or pass `--resolved-from out\manifest.csv` |
| `resolve-dermaamin` was interrupted | Run it again; it resumes |
| `study_prep.ps1` stops: `upload3\ already exists` | Rename or delete `upload3\` first (only when rebuilding from scratch) |
| `edits` refuses to write | `upload_edits\` exists; use `--force` only if no uploads have started |
| Step 3b missing from `summary.md` | `predictions_edits.csv` not present or no results yet; rerun `run_report.ps1` |
| `git push` rejected | `git pull`, then `git push` |
| Every file shows as modified | `git config core.autocrlf true` |
| `dashboard.html` shows code on GitHub | Open it from your own copy |

---

## Repository layout

| Path | What it is |
|---|---|
| `README.md`, `PLAN.md` | This guide; the study plan with decisions and status per step |
| `Claude outputs/f17k_testset.py` | Data pipeline: `prepare`, `resolve-dermaamin`, `download`, `sample`, `finalize`, `edits`, `score` (pilot) |
| `modelderm_runner.py` (also in `Claude outputs/`) | Selenium runner: `run`, `reparse`, `validate` (pilot); keep both copies identical |
| `Claude outputs/study_analysis.py`, `dashboard_template.html` | Steps 6–9: `score`, `validate`, `report`, `dashboard` |
| `pilot.ps1`, `pilot2.ps1`, `study_prep.ps1`, `run_report.ps1` | Helper scripts (see [Command reference](#powershell-helpers)) |
| `ModelDerm.side` | Selenium IDE recording the selectors come from |
| `fitzpatrick17k.csv` | Original dataset metadata |
| `out/manifest.csv`, `out/dermaamin_media.json`, `out/download_status.csv` | Cleaned metadata, cached DermaAmin index, last download log |
| `out/images/` | Downloaded images (`<md5hash>.jpg`) |
| `out/categories.csv` | Label → category / owner / core |
| `out/pilot*.csv`, `upload/`, `upload2/`, `evidence/`, `evidence2/`, `predictions_pilot*.csv` | Pilots 1 and 2 |
| `out/study_candidates.csv`, `out/study.csv`, `out/study_dropped.csv`, `upload3/` | Study set (516) |
| `predictions_study.csv`, `predictions_study_attempts.csv`, `evidence3/` | Main run results |
| `out/edits.csv`, `upload_edits/`, `predictions_edits.csv`, `predictions_edits_attempts.csv`, `evidence_edits/` | Step 3b |
| `label_map.csv`, `out/label_map_template.csv` | ModelDerm names → labels (AI-derived); blank template |
| `review/annotations.csv` | Context labels (AI-derived) |
| `review/annotations_draft.csv`, `body_part_drafts.csv`, `annotate.html`, `review_template.html`, `build_review_page.py`, `merge_annotations.py` | Drafts and the optional human-review tools (not used) |
| `upload3_reencoded/`, `out/retry_reencoded.csv` | Re-saved copies for a final retry (not needed in the end) |
| `reports/` | Final results |
| `reports_partial/` | 159-image test run, kept for reference |

---

## Acknowledgements

- Groh et al., *Evaluating Deep Neural Networks Trained on Clinical Images in Dermatology with the Fitzpatrick 17k Dataset* (CVPR Workshops 2021), and the Fitzpatrick17k repository.
- Model Dermatology / ModelDerm by Seung Seog Han and colleagues.
- Image sources: DermaAmin and Atlas Dermatológico.
- Analysis code, AI-derived labels and documentation drafted with Claude (Anthropic).
