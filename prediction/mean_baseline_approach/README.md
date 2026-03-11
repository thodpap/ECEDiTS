# Mean Baseline Approach

This folder contains a simple regression baseline that predicts the training-set mean power value for every validation and future-test sample.

Usage:

```bash
python mean_baseline_prediction.py --csv ../datasets/job_table.csv --output_json
```

The script:

- uses the same chronological split logic as the MLP approach
- predicts the train-set mean for every sample
- reports `MAE`, `RMSE`, `R2`, `MAPE_%`, and `Median_AE`
- writes per-sample future-test predictions to a CSV file in this folder