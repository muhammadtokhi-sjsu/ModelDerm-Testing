# Validation (core labels, all view, metric: top3)

**Overall: PASS**

Rules: top3 at least 50% in every skin-type group with at least 20 images, and a gap of at most 15 points between the best and worst skin-type group. Other rows are reported for context and do not affect the verdict. Accuracy counts generic answers as correct (see step 5).

| Rule | Gated | Result | Detail |
|---|---|---|---|
| Skin type I-II: top3 >= 50% | yes | pass | 64.4% (95% CI 55%–72%, n=118) |
| Skin type III-IV: top3 >= 50% | yes | pass | 54.2% (95% CI 45%–63%, n=120) |
| Skin type V-VI: top3 >= 50% | yes | pass | 56.4% (95% CI 47%–65%, n=110) |
| Skin type: largest gap <= 15 points | yes | pass | 10.2 points (I-II 64.4% vs III-IV 54.2%); confidence intervals overlap: the gap may be chance |
| Acne, sebaceous: skin-type gap | no | misses | 30.3 points (I-II 90% vs V-VI 60%, n=31/35); statistically clear; reported only |
| Infections and infestations: skin-type gap | no | misses | 22.1 points (V-VI 42% vs III-IV 20%, n=38/40); intervals overlap; reported only |
| Inflammatory, chronic: skin-type gap | no | misses | 24.8 points (I-II 72% vs V-VI 47%, n=18/19); intervals overlap; reported only |
| Tumors, pigmented: skin-type gap | no | meets | 11.5 points (V-VI 89% vs I-II 77%, n=18/31); intervals overlap; reported only |
| Category Acne, sebaceous: top3 >= 50% | no | meets | 73.2% (95% CI 64%–81%, n=97); reported only |
| Category Infections and infestations: top3 >= 50% | no | misses | 29.9% (95% CI 22%–39%, n=117); reported only |
| Category Inflammatory, chronic: top3 >= 50% | no | meets | 60.7% (95% CI 48%–72%, n=56); reported only |
| Category Tumors, pigmented: top3 >= 50% | no | meets | 80.0% (95% CI 70%–87%, n=80); reported only |
| Missed malignancies | no | – | 7 of 50 malignant images had no malignant diagnosis in the top 5 (14.0%); reported only |
