# Validation (core labels, all view, metric: top3)

**PARTIAL RUN: the metrics come from an incomplete run. This verdict is for testing only.**

**Overall: FAIL** (3 gated rule(s) failed)

Rules: top3 at least 50% in every skin-type group with at least 20 images, and a gap of at most 15 points between the best and worst skin-type group. Other rows are reported for context and do not affect the verdict. Accuracy counts generic answers as correct (see step 5).

| Rule | Gated | Result | Detail |
|---|---|---|---|
| Skin type I-II: top3 >= 50% | yes | pass | 63.2% (95% CI 47%–77%, n=38) |
| Skin type III-IV: top3 >= 50% | yes | **FAIL** | 47.8% (95% CI 34%–62%, n=46) |
| Skin type V-VI: top3 >= 50% | yes | **FAIL** | 46.0% (95% CI 31%–62%, n=37) |
| Skin type: largest gap <= 15 points | yes | **FAIL** | 17.2 points (I-II 63.2% vs V-VI 46.0%); confidence intervals overlap: the gap may be chance |
| Acne, sebaceous: skin-type gap | no | misses | 34.5 points (I-II 92% vs V-VI 57%, n=12/14); intervals overlap; reported only |
| Infections and infestations: skin-type gap | no | meets | 4.6 points (I-II 20% vs III-IV 15%, n=10/13); intervals overlap; reported only |
| Inflammatory, chronic: skin-type gap | no | misses | 15.6 points (III-IV 56% vs V-VI 40%, n=9/5); intervals overlap; reported only |
| Tumors, pigmented: skin-type gap | no | misses | 45.5 points (V-VI 100% vs III-IV 55%, n=5/11); intervals overlap; reported only |
| Category Acne, sebaceous: top3 >= 50% | no | meets | 71.8% (95% CI 56%–83%, n=39); reported only |
| Category Infections and infestations: top3 >= 50% | no | misses | 16.2% (95% CI 8%–31%, n=37); reported only |
| Category Inflammatory, chronic: top3 >= 50% | no | meets | 50.0% (95% CI 29%–71%, n=18); reported only |
| Category Tumors, pigmented: top3 >= 50% | no | meets | 71.4% (95% CI 53%–85%, n=28); reported only |
| Missed malignancies | no | – | 3 of 16 malignant images had no malignant diagnosis in the top 5 (18.8%); reported only |
