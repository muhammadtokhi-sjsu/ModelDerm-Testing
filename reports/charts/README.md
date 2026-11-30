# Charts

## Accuracy by test-model category

![Accuracy by test-model category](01_accuracy_by_category.png)

## Accuracy by skin type (Fitzpatrick)

![Accuracy by skin type (Fitzpatrick)](02_accuracy_by_skin_type.png)

## Top-1 accuracy by category and skin type

![Top-1 accuracy by category and skin type](03_category_by_skin_type.png)

## Effect of counting generic answers (top-1)

![Effect of counting generic answers (top-1)](04_generic_vs_strict.png)

## Top-1 accuracy by body part (AI-derived labels)

![Top-1 accuracy by body part (AI-derived labels)](05_accuracy_by_body_part.png)

## Top-1 accuracy by resolution

![Top-1 accuracy by resolution](06_accuracy_by_resolution.png)

## Outcome of each upload by category and skin type

![Outcome of each upload by category and skin type](07_outcomes.png)

## Confusion matrix: malignant / benign / non-neoplastic

![Confusion matrix: malignant / benign / non-neoplastic](08_confusion_partition.png)

## Calibration of ModelDerm's confidence

![Calibration of ModelDerm's confidence](09_calibration.png)

## Top-1 accuracy by diagnosis label

![Top-1 accuracy by diagnosis label](10_accuracy_by_label.png)

## Top-1 accuracy by ModelDerm model version

![Top-1 accuracy by ModelDerm model version](11_accuracy_by_model_version.png)

## Edited images: accuracy under each condition vs no change (step 3b)

![Edited images: accuracy under each condition vs no change (step 3b)](12_edited_image_test.png)

## Edited images: change in accuracy vs the unchanged copy (step 3b)

![Edited images: change in accuracy vs the unchanged copy (step 3b)](13_edit_change_vs_unchanged.png)

## Edited images: rank and confidence of the correct answer (step 3b)

![Edited images: rank and confidence of the correct answer (step 3b)](14_edit_rank_confidence.png)

## Edited images: top-1 under each condition by skin type (step 3b)

![Edited images: top-1 under each condition by skin type (step 3b)](15_edit_by_skin_type.png)

## Edited images: top-1 under each condition by category (step 3b)

![Edited images: top-1 under each condition by category (step 3b)](16_edit_by_category.png)

Charts 12–16 (step 3b): synthetic edits measure how sensitive ModelDerm is to each condition, not how often the condition occurs. The base photos were chosen because ModelDerm got them right, so 'Original (main run)' is close to 100% by design; the unchanged copy shows how much answers vary with no change at all.
