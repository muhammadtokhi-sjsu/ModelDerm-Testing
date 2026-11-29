# Study results

**PARTIAL RUN: 342 of 516 images not yet run. Numbers are for testing only; do not quote.**

Images in study: 516. Outcomes: not_run 342, ok 159, possibly_throttled 10, rejected_quality 5.
ModelDerm model version(s) seen: v.20250523, v.20250622, v.20250624, v.20250626.
Exact duplicate copies are counted once. Body part, quality and the label map are AI-derived and not human-verified.
Generic answers (e.g. 'Skin Cancer') count as correct in Top-1/Top-3; 'Strict' uses specific disease names only.
Category top-1: ModelDerm's top answer belongs to the right test-model category.
Skin-type tables leave out images whose duplicate copies have conflicting Fitzpatrick ratings.
**ModelDerm served more than one model version** (v.20250523: 33, v.20250622: 43, v.20250624: 64, v.20250626: 19 images). Versions alternate between consecutive uploads, so the service appears to spread requests across servers running different models. Results are also broken down by version, and the duplicate-photo consistency check notes which version answered each copy.

## Core results (all images)

### Overall

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| ALL | 122 | 48.4% | 40–57 | 51.6% | 43–60 | 35.2% | 54.1% | 0.51 |

### By test-model category

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic | 18 | 33.3% | 16–56 | 50.0% | 29–71 | 33.3% | 38.9% | 0.43 |
| Infections and infestations | 37 | 13.5% | 6–28 | 16.2% | 8–31 | 10.8% | 16.2% | 0.18 |
| Acne, sebaceous | 39 | 71.8% | 56–83 | 71.8% | 56–83 | 61.5% | 76.9% | 0.72 |
| Tumors, pigmented | 28 | 71.4% | 53–85 | 71.4% | 53–85 | 32.1% | 82.1% | 0.71 |

### By skin type (Fitzpatrick)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| I-II | 38 | 63.2% | 47–77 | 63.2% | 47–77 | 42.1% | 68.4% | 0.64 |
| III-IV | 46 | 45.7% | 32–60 | 47.8% | 34–62 | 32.6% | 56.5% | 0.49 |
| V-VI | 37 | 37.8% | 24–54 | 45.9% | 31–62 | 32.4% | 37.8% | 0.42 |

### By category × skin type

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic × I-II | 4 | 50.0% | 15–85 | 50.0% | 15–85 | 50.0% | 50.0% | 0.50 |
| Inflammatory, chronic × III-IV | 9 | 44.4% | 19–73 | 55.6% | 27–81 | 44.4% | 55.6% | 0.56 |
| Inflammatory, chronic × V-VI | 5 | 0.0% | 0–43 | 40.0% | 12–77 | 0.0% | 0.0% | 0.13 |
| Infections and infestations × I-II | 10 | 20.0% | 6–51 | 20.0% | 6–51 | 10.0% | 20.0% | 0.23 |
| Infections and infestations × III-IV | 13 | 15.4% | 4–42 | 15.4% | 4–42 | 15.4% | 23.1% | 0.21 |
| Infections and infestations × V-VI | 13 | 7.7% | 1–33 | 15.4% | 4–42 | 7.7% | 7.7% | 0.13 |
| Acne, sebaceous × I-II | 12 | 91.7% | 65–99 | 91.7% | 65–99 | 75.0% | 100.0% | 0.92 |
| Acne, sebaceous × III-IV | 13 | 69.2% | 42–87 | 69.2% | 42–87 | 53.8% | 76.9% | 0.69 |
| Acne, sebaceous × V-VI | 14 | 57.1% | 33–79 | 57.1% | 33–79 | 57.1% | 57.1% | 0.57 |
| Tumors, pigmented × I-II | 12 | 75.0% | 47–91 | 75.0% | 47–91 | 33.3% | 83.3% | 0.75 |
| Tumors, pigmented × III-IV | 11 | 54.5% | 28–79 | 54.5% | 28–79 | 18.2% | 72.7% | 0.55 |
| Tumors, pigmented × V-VI | 5 | 100.0% | 57–100 | 100.0% | 57–100 | 60.0% | 100.0% | 1.00 |

### By body part (AI-derived labels)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| arms_legs | 8 | 50.0% | 22–78 | 50.0% | 22–78 | 37.5% | 50.0% | 0.50 |
| face | 36 | 66.7% | 50–80 | 66.7% | 50–80 | 50.0% | 72.2% | 0.67 |
| generalized | 3 | 33.3% | 6–79 | 33.3% | 6–79 | 33.3% | 33.3% | 0.42 |
| genital_groin | 2 | 50.0% | 9–91 | 50.0% | 9–91 | 0.0% | 50.0% | 0.50 |
| hands_feet | 29 | 20.7% | 10–38 | 27.6% | 15–46 | 17.2% | 24.1% | 0.26 |
| scalp | 3 | 100.0% | 44–100 | 100.0% | 44–100 | 100.0% | 100.0% | 1.00 |
| skin_folds | 5 | 0.0% | 0–43 | 20.0% | 4–62 | 0.0% | 0.0% | 0.07 |
| torso | 14 | 57.1% | 33–79 | 57.1% | 33–79 | 42.9% | 71.4% | 0.60 |
| unclear | 22 | 54.5% | 35–73 | 59.1% | 39–77 | 31.8% | 63.6% | 0.57 |

### By resolution

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| near_min | 8 | 87.5% | 53–98 | 87.5% | 53–98 | 50.0% | 87.5% | 0.88 |
| adequate | 114 | 45.6% | 37–55 | 49.1% | 40–58 | 34.2% | 51.8% | 0.49 |

### Dermatologist-confirmed vs unreviewed

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| confirmed | 24 | 75.0% | 55–88 | 75.0% | 55–88 | 50.0% | 75.0% | 0.75 |
| unreviewed | 98 | 41.8% | 33–52 | 45.9% | 36–56 | 31.6% | 49.0% | 0.45 |

### By ModelDerm model version (assigned by the service per upload)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| v.20250523 | 28 | 42.9% | 27–61 | 50.0% | 33–67 | 32.1% | 46.4% | 0.49 |
| v.20250622 | 30 | 56.7% | 39–73 | 60.0% | 42–75 | 46.7% | 63.3% | 0.59 |
| v.20250624 | 52 | 44.2% | 32–58 | 46.2% | 33–59 | 26.9% | 50.0% | 0.46 |
| v.20250626 | 12 | 58.3% | 32–81 | 58.3% | 32–81 | 50.0% | 66.7% | 0.58 |

## Core results (excluding suspect labels)

### Overall

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| ALL | 120 | 49.2% | 40–58 | 52.5% | 44–61 | 35.8% | 55.0% | 0.52 |

### By test-model category

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic | 18 | 33.3% | 16–56 | 50.0% | 29–71 | 33.3% | 38.9% | 0.43 |
| Infections and infestations | 35 | 14.3% | 6–29 | 17.1% | 8–33 | 11.4% | 17.1% | 0.19 |
| Acne, sebaceous | 39 | 71.8% | 56–83 | 71.8% | 56–83 | 61.5% | 76.9% | 0.72 |
| Tumors, pigmented | 28 | 71.4% | 53–85 | 71.4% | 53–85 | 32.1% | 82.1% | 0.71 |

### By skin type (Fitzpatrick)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| I-II | 37 | 64.9% | 49–78 | 64.9% | 49–78 | 43.2% | 70.3% | 0.66 |
| III-IV | 46 | 45.7% | 32–60 | 47.8% | 34–62 | 32.6% | 56.5% | 0.49 |
| V-VI | 37 | 37.8% | 24–54 | 45.9% | 31–62 | 32.4% | 37.8% | 0.42 |

### By category × skin type

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic × I-II | 4 | 50.0% | 15–85 | 50.0% | 15–85 | 50.0% | 50.0% | 0.50 |
| Inflammatory, chronic × III-IV | 9 | 44.4% | 19–73 | 55.6% | 27–81 | 44.4% | 55.6% | 0.56 |
| Inflammatory, chronic × V-VI | 5 | 0.0% | 0–43 | 40.0% | 12–77 | 0.0% | 0.0% | 0.13 |
| Infections and infestations × I-II | 9 | 22.2% | 6–55 | 22.2% | 6–55 | 11.1% | 22.2% | 0.25 |
| Infections and infestations × III-IV | 13 | 15.4% | 4–42 | 15.4% | 4–42 | 15.4% | 23.1% | 0.21 |
| Infections and infestations × V-VI | 13 | 7.7% | 1–33 | 15.4% | 4–42 | 7.7% | 7.7% | 0.13 |
| Acne, sebaceous × I-II | 12 | 91.7% | 65–99 | 91.7% | 65–99 | 75.0% | 100.0% | 0.92 |
| Acne, sebaceous × III-IV | 13 | 69.2% | 42–87 | 69.2% | 42–87 | 53.8% | 76.9% | 0.69 |
| Acne, sebaceous × V-VI | 14 | 57.1% | 33–79 | 57.1% | 33–79 | 57.1% | 57.1% | 0.57 |
| Tumors, pigmented × I-II | 12 | 75.0% | 47–91 | 75.0% | 47–91 | 33.3% | 83.3% | 0.75 |
| Tumors, pigmented × III-IV | 11 | 54.5% | 28–79 | 54.5% | 28–79 | 18.2% | 72.7% | 0.55 |
| Tumors, pigmented × V-VI | 5 | 100.0% | 57–100 | 100.0% | 57–100 | 60.0% | 100.0% | 1.00 |

## Outcomes and rejections (core, all images)

| Group | Tried | Quality gate | Server rejected | Possibly throttled | Other errors |
|---|---|---|---|---|---|
| ALL | 135 | 4 (3.0%) | 0 (0.0%) | 9 (6.7%) | 0 (0.0%) |
| Inflammatory, chronic | 20 | 1 (5.0%) | 0 (0.0%) | 1 (5.0%) | 0 (0.0%) |
| Infections and infestations | 45 | 2 (4.4%) | 0 (0.0%) | 6 (13.3%) | 0 (0.0%) |
| Acne, sebaceous | 40 | 0 (0.0%) | 0 (0.0%) | 1 (2.5%) | 0 (0.0%) |
| Tumors, pigmented | 30 | 1 (3.3%) | 0 (0.0%) | 1 (3.3%) | 0 (0.0%) |
| I-II | 43 | 2 (4.7%) | 0 (0.0%) | 3 (7.0%) | 0 (0.0%) |
| III-IV | 48 | 0 (0.0%) | 0 (0.0%) | 2 (4.2%) | 0 (0.0%) |
| V-VI | 43 | 2 (4.7%) | 0 (0.0%) | 4 (9.3%) | 0 (0.0%) |

Below minimum resolution (pilot 2): 7 of 95 images were under 250 px and were not accepted by ModelDerm.

## Missed malignancies (core)

3 of 16 malignant images had no malignant diagnosis in ModelDerm's top 5 (18.8%). Of those, 2 were still triaged to DERMATOLOGIST.

| Image | Label | Skin type | ModelDerm top answer | Triage |
|---|---|---|---|---|
| T00063 | basal cell carcinoma | I-II | Porokeratosis | DERMATOLOGIST |
| T00064 | melanoma | III-IV | Melanocytic nevus | DERMATOLOGIST |
| T00082 | malignant melanoma | I-II | Hidradenitis suppurativa | GENERAL PHYSICIAN |

## Calibration (core, top answer)

| Confidence of top answer | n | Mean confidence | Actually correct | 95% CI |
|---|---|---|---|---|
| 0.0–0.2 | 8 | 0.16 | 12.5% | 2–47 |
| 0.2–0.4 | 36 | 0.28 | 30.6% | 18–47 |
| 0.4–0.6 | 25 | 0.49 | 40.0% | 23–59 |
| 0.6–0.8 | 18 | 0.66 | 50.0% | 29–71 |
| 0.8–1.0 | 35 | 0.89 | 80.0% | 64–90 |

## Consistency on exact duplicate photos

1 of 16 duplicate pairs have results for both copies. Same top answer: 1/1; same top-5 in the same order: 0/1.

| Original | Copy | Top answer (original) | Top answer (copy) | Score difference | Model versions |
|---|---|---|---|---|---|
| T00086 | T00155 | Mucocele | Mucocele | 0.01 | 0624 / 0624 |

## Supplementary labels (not in the test model)


### Overall

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| ALL | 36 | 44.4% | 30–60 | 63.9% | 48–78 | 36.1% | 8.3% | 0.58 |

### By category

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Acne, sebaceous | 7 | 85.7% | 49–97 | 85.7% | 49–97 | 85.7% | 0.0% | 0.86 |
| Inflammatory, chronic | 18 | 27.8% | 12–51 | 61.1% | 39–80 | 27.8% | 16.7% | 0.49 |
| Skin tumors | 11 | 45.5% | 21–72 | 54.5% | 28–79 | 18.2% | 0.0% | 0.56 |
