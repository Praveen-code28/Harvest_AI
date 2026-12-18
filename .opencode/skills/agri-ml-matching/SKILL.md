---
name: Agricultural Matching and ML
description: Use for buyer matching, surplus urgency scoring, crop price intelligence, demand forecasting or agricultural data pipelines in HarvestAI.
---
# Agricultural Matching and ML

## Buyer matching baseline
Use transparent normalized features such as crop compatibility, available/requested quantity fit, location/distance, quality grade, price compatibility, delivery constraints and urgency. Define weights and missing-value behavior explicitly. Return score breakdowns and human-readable match reasons. Add deterministic unit tests.

## Surplus urgency
Treat urgency as an operational estimate, not a food-safety guarantee. Record harvest time, stated quality/condition and user-provided urgency/best-before estimate. Do not infer safe consumption windows without validated crop-specific data.

## Price/demand ML
Before training, inspect source, licensing/terms, timestamps, market coverage, crop names, units, missingness, outliers and data leakage. Use chronological splits for temporal prediction. Compare with a naive baseline. Report MAE/RMSE and MAPE only where denominators make it meaningful. Record model version, training window, evaluation window and source.

If there is not enough trustworthy data, return a transparent rule-based baseline or “insufficient data”; never fabricate metrics, forecasts or confidence.
