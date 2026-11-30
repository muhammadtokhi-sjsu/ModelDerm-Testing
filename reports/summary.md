# Study results

Images in study: 516. Outcomes: ok 479, ok_after_server_error 13, rejected_quality 24.
ModelDerm model version(s) seen: v.20250523, v.20250622, v.20250624, v.20250626.
Exact duplicate copies are counted once. Body part, quality and the label map are AI-derived and not human-verified.
Generic answers (e.g. 'Skin Cancer') count as correct in Top-1/Top-3; 'Strict' uses specific disease names only.
Category top-1: ModelDerm's top answer belongs to the right test-model category.
Skin-type tables leave out images whose duplicate copies have conflicting Fitzpatrick ratings.
**ModelDerm served more than one model version** (v.20250523: 118, v.20250622: 147, v.20250624: 158, v.20250626: 69 images). Versions alternate between consecutive uploads, so the service appears to spread requests across servers running different models. Results are also broken down by version, and the duplicate-photo consistency check notes which version answered each copy.

## Core results (all images)

### Overall

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| ALL | 350 | 51.1% | 46–56 | 58.3% | 53–63 | 37.1% | 56.3% | 0.55 |

### By test-model category

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic | 56 | 50.0% | 37–63 | 60.7% | 48–72 | 50.0% | 55.4% | 0.56 |
| Infections and infestations | 117 | 23.9% | 17–32 | 29.9% | 22–39 | 22.2% | 27.4% | 0.28 |
| Acne, sebaceous | 97 | 64.9% | 55–74 | 73.2% | 64–81 | 53.6% | 69.1% | 0.70 |
| Tumors, pigmented | 80 | 75.0% | 65–83 | 80.0% | 70–87 | 30.0% | 83.8% | 0.78 |

### By skin type (Fitzpatrick)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| I-II | 118 | 55.1% | 46–64 | 64.4% | 55–72 | 36.4% | 61.0% | 0.60 |
| III-IV | 120 | 50.8% | 42–60 | 54.2% | 45–63 | 35.0% | 57.5% | 0.54 |
| V-VI | 110 | 48.2% | 39–57 | 56.4% | 47–65 | 40.9% | 50.0% | 0.53 |

### By category × skin type

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic × I-II | 18 | 55.6% | 34–75 | 72.2% | 49–88 | 55.6% | 61.1% | 0.62 |
| Inflammatory, chronic × III-IV | 19 | 57.9% | 36–77 | 63.2% | 41–81 | 57.9% | 63.2% | 0.64 |
| Inflammatory, chronic × V-VI | 19 | 36.8% | 19–59 | 47.4% | 27–68 | 36.8% | 42.1% | 0.43 |
| Infections and infestations × I-II | 38 | 21.1% | 11–36 | 28.9% | 17–45 | 18.4% | 26.3% | 0.25 |
| Infections and infestations × III-IV | 40 | 17.5% | 9–32 | 20.0% | 10–35 | 15.0% | 22.5% | 0.20 |
| Infections and infestations × V-VI | 38 | 34.2% | 21–50 | 42.1% | 28–58 | 34.2% | 34.2% | 0.38 |
| Acne, sebaceous × I-II | 31 | 80.6% | 64–91 | 90.3% | 75–97 | 61.3% | 83.9% | 0.86 |
| Acne, sebaceous × III-IV | 30 | 70.0% | 52–83 | 70.0% | 52–83 | 53.3% | 73.3% | 0.71 |
| Acne, sebaceous × V-VI | 35 | 48.6% | 33–64 | 60.0% | 44–74 | 48.6% | 51.4% | 0.55 |
| Tumors, pigmented × I-II | 31 | 71.0% | 53–84 | 77.4% | 60–89 | 22.6% | 80.6% | 0.75 |
| Tumors, pigmented × III-IV | 31 | 71.0% | 53–84 | 77.4% | 60–89 | 29.0% | 83.9% | 0.74 |
| Tumors, pigmented × V-VI | 18 | 88.9% | 67–97 | 88.9% | 67–97 | 44.4% | 88.9% | 0.89 |

### By body part (AI-derived labels)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| arms_legs | 32 | 34.4% | 20–52 | 40.6% | 26–58 | 28.1% | 37.5% | 0.40 |
| face | 107 | 67.3% | 58–75 | 72.9% | 64–80 | 50.5% | 72.0% | 0.71 |
| generalized | 5 | 20.0% | 4–62 | 40.0% | 12–77 | 20.0% | 20.0% | 0.32 |
| genital_groin | 5 | 40.0% | 12–77 | 60.0% | 23–88 | 20.0% | 40.0% | 0.50 |
| hands_feet | 75 | 36.0% | 26–47 | 41.3% | 31–53 | 32.0% | 41.3% | 0.39 |
| scalp | 13 | 69.2% | 42–87 | 76.9% | 50–92 | 53.8% | 76.9% | 0.73 |
| skin_folds | 8 | 12.5% | 2–47 | 25.0% | 7–59 | 0.0% | 12.5% | 0.17 |
| torso | 43 | 41.9% | 28–57 | 48.8% | 35–63 | 37.2% | 48.8% | 0.47 |
| unclear | 62 | 61.3% | 49–72 | 71.0% | 59–81 | 29.0% | 67.7% | 0.67 |

### By resolution

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| near_min | 16 | 81.2% | 57–93 | 81.2% | 57–93 | 50.0% | 81.2% | 0.81 |
| adequate | 334 | 49.7% | 44–55 | 57.2% | 52–62 | 36.5% | 55.1% | 0.54 |

### Dermatologist-confirmed vs unreviewed

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| confirmed | 62 | 67.7% | 55–78 | 74.2% | 62–83 | 43.5% | 69.4% | 0.72 |
| unreviewed | 288 | 47.6% | 42–53 | 54.9% | 49–61 | 35.8% | 53.5% | 0.52 |

### By ModelDerm model version (assigned by the service per upload)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| v.20250523 | 82 | 51.2% | 41–62 | 62.2% | 51–72 | 36.6% | 54.9% | 0.57 |
| v.20250622 | 101 | 47.5% | 38–57 | 55.4% | 46–65 | 35.6% | 53.5% | 0.52 |
| v.20250624 | 116 | 50.0% | 41–59 | 54.3% | 45–63 | 31.0% | 55.2% | 0.53 |
| v.20250626 | 51 | 60.8% | 47–73 | 66.7% | 53–78 | 54.9% | 66.7% | 0.63 |

## Core results (excluding suspect labels)

### Overall

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| ALL | 347 | 51.6% | 46–57 | 58.5% | 53–64 | 37.5% | 56.5% | 0.56 |

### By test-model category

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic | 56 | 50.0% | 37–63 | 60.7% | 48–72 | 50.0% | 55.4% | 0.56 |
| Infections and infestations | 115 | 24.3% | 17–33 | 30.4% | 23–39 | 22.6% | 27.8% | 0.28 |
| Acne, sebaceous | 96 | 65.6% | 56–74 | 72.9% | 63–81 | 54.2% | 68.8% | 0.70 |
| Tumors, pigmented | 80 | 75.0% | 65–83 | 80.0% | 70–87 | 30.0% | 83.8% | 0.78 |

### By skin type (Fitzpatrick)

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| I-II | 117 | 55.6% | 47–64 | 65.0% | 56–73 | 36.8% | 61.5% | 0.60 |
| III-IV | 120 | 50.8% | 42–60 | 54.2% | 45–63 | 35.0% | 57.5% | 0.54 |
| V-VI | 110 | 48.2% | 39–57 | 56.4% | 47–65 | 40.9% | 50.0% | 0.53 |

### By category × skin type

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Inflammatory, chronic × I-II | 18 | 55.6% | 34–75 | 72.2% | 49–88 | 55.6% | 61.1% | 0.62 |
| Inflammatory, chronic × III-IV | 19 | 57.9% | 36–77 | 63.2% | 41–81 | 57.9% | 63.2% | 0.64 |
| Inflammatory, chronic × V-VI | 19 | 36.8% | 19–59 | 47.4% | 27–68 | 36.8% | 42.1% | 0.43 |
| Infections and infestations × I-II | 37 | 21.6% | 11–37 | 29.7% | 17–46 | 18.9% | 27.0% | 0.26 |
| Infections and infestations × III-IV | 40 | 17.5% | 9–32 | 20.0% | 10–35 | 15.0% | 22.5% | 0.20 |
| Infections and infestations × V-VI | 38 | 34.2% | 21–50 | 42.1% | 28–58 | 34.2% | 34.2% | 0.38 |
| Acne, sebaceous × I-II | 31 | 80.6% | 64–91 | 90.3% | 75–97 | 61.3% | 83.9% | 0.86 |
| Acne, sebaceous × III-IV | 30 | 70.0% | 52–83 | 70.0% | 52–83 | 53.3% | 73.3% | 0.71 |
| Acne, sebaceous × V-VI | 35 | 48.6% | 33–64 | 60.0% | 44–74 | 48.6% | 51.4% | 0.55 |
| Tumors, pigmented × I-II | 31 | 71.0% | 53–84 | 77.4% | 60–89 | 22.6% | 80.6% | 0.75 |
| Tumors, pigmented × III-IV | 31 | 71.0% | 53–84 | 77.4% | 60–89 | 29.0% | 83.9% | 0.74 |
| Tumors, pigmented × V-VI | 18 | 88.9% | 67–97 | 88.9% | 67–97 | 44.4% | 88.9% | 0.89 |

## Outcomes and rejections (core, all images)

| Group | Tried | Quality gate | Server rejected | Possibly throttled | Other errors |
|---|---|---|---|---|---|
| ALL | 369 | 19 (5.1%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| Inflammatory, chronic | 61 | 5 (8.2%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| Infections and infestations | 124 | 7 (5.6%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| Acne, sebaceous | 101 | 4 (4.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| Tumors, pigmented | 83 | 3 (3.6%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| I-II | 126 | 8 (6.3%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| III-IV | 122 | 2 (1.6%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |
| V-VI | 119 | 9 (7.6%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |

Below minimum resolution (pilot 2): 7 of 95 images were under 250 px and were not accepted by ModelDerm.

## Missed malignancies (core)

7 of 50 malignant images had no malignant diagnosis in ModelDerm's top 5 (14.0%). Of those, 3 were still triaged to DERMATOLOGIST.

| Image | Label | Skin type | ModelDerm top answer | Triage |
|---|---|---|---|---|
| T00063 | basal cell carcinoma | I-II | Porokeratosis | DERMATOLOGIST |
| T00064 | melanoma | III-IV | Melanocytic nevus | DERMATOLOGIST |
| T00082 | malignant melanoma | I-II | Hidradenitis suppurativa | GENERAL PHYSICIAN |
| T00199 | melanoma | V-VI | Prurigo nodularis | GENERAL PHYSICIAN |
| T00370 | melanoma | I-II | Callus | GENERAL PHYSICIAN |
| T00393 | malignant melanoma | III-IV | Congenital nevus | DERMATOLOGIST |
| T00436 | lentigo maligna | I-II | Blue nevus | GENERAL PHYSICIAN |

## Calibration (core, top answer)

| Confidence of top answer | n | Mean confidence | Actually correct | 95% CI |
|---|---|---|---|---|
| 0.0–0.2 | 16 | 0.16 | 6.2% | 1–28 |
| 0.2–0.4 | 106 | 0.29 | 30.2% | 22–39 |
| 0.4–0.6 | 84 | 0.49 | 51.2% | 41–62 |
| 0.6–0.8 | 61 | 0.69 | 60.7% | 48–72 |
| 0.8–1.0 | 83 | 0.90 | 79.5% | 70–87 |

## Consistency on exact duplicate photos

15 of 16 duplicate pairs have results for both copies. Same top answer: 15/15; same top-5 in the same order: 1/15.

| Original | Copy | Top answer (original) | Top answer (copy) | Score difference | Model versions |
|---|---|---|---|---|---|
| T00086 | T00155 | Mucocele | Mucocele | 0.01 | 0624 / 0624 |
| T00157 | T00215 | Milia | Milia | 0.01 | 0624 / 0622 |
| T00083 | T00220 | Nonspecific (Normal) Nonspecific (normal) | Nonspecific (Normal) Nonspecific (normal) | 0.08 | 0523 / 0523 |
| T00062 | T00279 | Hidradenitis suppurativa | Hidradenitis suppurativa | 0.04 | 0622 / 0626 |
| T00233 | T00282 | Furuncle | Furuncle | 0.01 | 0626 / 0622 |
| T00055 | T00351 | Skin Cancer | Skin Cancer | 0.03 | 0624 / 0622 |
| T00344 | T00366 | Acne | Acne | 0.0 | 0622 / 0622 |
| T00024 | T00403 | Wart | Wart | 0.02 | 0624 / 0622 |
| T00042 | T00419 | Wart | Wart | 0.02 | 0626 / 0622 |
| T00029 | T00421 | Lentigo | Lentigo | 0.08 | 0622 / 0622 |
| T00195 | T00435 | Seborrheic dermatitis | Seborrheic dermatitis | 0.03 | 0622 / 0622 |
| T00004 | T00438 | Wart | Wart | 0.05 | 0523 / 0523 |
| T00253 | T00441 | Purpura | Purpura | 0.02 | 0622 / 0624 |
| T00322 | T00467 | Dermatofibroma | Dermatofibroma | 0.1 | 0523 / 0624 |
| T00062 | T00503 | Hidradenitis suppurativa | Hidradenitis suppurativa | 0.01 | 0622 / 0624 |

## Supplementary labels (not in the test model)


### Overall

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| ALL | 126 | 46.8% | 38–56 | 64.3% | 56–72 | 38.9% | 15.1% | 0.57 |

### By category

| Group | n | Top-1 | 95% CI | Top-3 | 95% CI | Strict top-1 | Category top-1 | MRR |
|---|---|---|---|---|---|---|---|---|
| Acne, sebaceous | 20 | 70.0% | 48–85 | 90.0% | 70–97 | 70.0% | 5.0% | 0.78 |
| Inflammatory, chronic | 65 | 30.8% | 21–43 | 53.8% | 42–65 | 30.8% | 27.7% | 0.44 |
| Skin tumors | 41 | 61.0% | 46–74 | 68.3% | 53–80 | 36.6% | 0.0% | 0.67 |

## Edited-image condition test (step 3b)

40 base images (40 with ModelDerm's top answer correct, 0 with the correct answer in its top 3), each uploaded with one controlled change. Outcomes: ok 217, rejected_quality 23.
"Still correct" uses only bases whose top answer was correct, so 100% means the change made no difference. Rank change: positions the correct answer moved compared with the main run (positive = worse; not in the top 5 counts as 6). Synthetic edits show sensitivity to each condition, not how often it happens in real use.

| Condition | Sent | Quality gate | Still correct (top-1) | 95% CI | Still in top 3 | Mean rank change | Mean confidence change |
|---|---|---|---|---|---|---|---|
| Unchanged copy | 40 | 0 (0.0%) | 97.5% (n=40) | 87–100 | 100.0% | +0.05 | +0.01 |
| Slight blur | 40 | 15 (37.5%) | 72.0% (n=25) | 52–86 | 80.0% | +0.96 | -0.15 |
| Blurry | 40 | 0 (0.0%) | 7.5% (n=40) | 3–20 | 25.0% | +3.73 | -0.15 |
| Dark | 40 | 1 (2.5%) | 94.9% (n=39) | 83–99 | 100.0% | +0.08 | -0.02 |
| Overexposed | 40 | 6 (15.0%) | 55.9% (n=34) | 39–71 | 73.5% | +1.41 | -0.12 |
| Lesion cut off at edge | 40 | 1 (2.5%) | 74.4% (n=39) | 59–85 | 84.6% | +0.79 | -0.07 |

### Compared with no change

Two references: **Original (main run)**, each photo's own result in the main study, and **Unchanged copy**, the same photo uploaded again without edits in the same session as the edited copies. Here a quality-gate refusal counts as a miss, because the edit stopped ModelDerm from answering. Changes are paired per photo (edited copy minus unchanged copy), so session and model-version noise largely cancels out. pp = percentage points; rank: positive = the correct answer moved down (6 = not in the top 5 or refused); confidence: the score ModelDerm gave the correct answer (0 if it was not listed), in points.

| Condition | Correct (top-1) | 95% CI | Correct (top-3) | Change in top-1 vs unchanged | Change in top-3 | Change in rank | Change in confidence | Pairs |
|---|---|---|---|---|---|---|---|---|
| Original (main run) | 100.0% (n=40) | 91–100 | 100.0% | – | – | – | – | – |
| Unchanged copy | 97.5% (n=40) | 87–100 | 100.0% | reference | reference | reference | reference | – |
| Slight blur | 45.0% (n=40) | 31–60 | 50.0% | -52 pp (-70 to -35) | -50 pp (-66 to -34) | +2.42 (+1.66 to +3.19) | -39 pp (-48 to -29) | 40 |
| Blurry | 7.5% (n=40) | 3–20 | 25.0% | -90 pp (-99 to -81) | -75 pp (-89 to -61) | +3.67 (+3.09 to +4.26) | -59 pp (-67 to -51) | 40 |
| Dark | 92.5% (n=40) | 80–97 | 97.5% | -5 pp (-15 to +5) | -2 pp (-7 to +2) | +0.15 (-0.14 to +0.44) | -4 pp (-9 to +0) | 40 |
| Overexposed | 47.5% (n=40) | 33–63 | 62.5% | -50 pp (-66 to -34) | -38 pp (-53 to -22) | +1.90 (+1.22 to +2.58) | -33 pp (-42 to -23) | 40 |
| Lesion cut off at edge | 72.5% (n=40) | 57–84 | 82.5% | -25 pp (-39 to -11) | -18 pp (-29 to -6) | +0.85 (+0.34 to +1.36) | -16 pp (-22 to -9) | 40 |

Largest drop in top-1 accuracy compared with the unchanged copy: **Blurry** (-90 pp). Per category and skin type: `edits_metrics.csv` (breakdowns edit_x_category, edit_x_fitzpatrick) and charts 15–16.

65 of 217 edited images were answered by the same model version as their base; the other 152 by a different version, which adds noise to the comparison with the main run (the unchanged copies show how much).
