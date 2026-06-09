# Datacenter Power Prediction Workload Benchmarking

This folder contains the results of rerunning the machine learning and deep learning prediction models on the PM100 dataset. All predictions are generated on the **future test split** (newest 20% of jobs).

## Consolidated Model Comparison

| Model | MAE (W) | MedAE (W) | RMSE (W) | NRMSE | MBE (W) | R² | MAPE (%) | WMAPE (%) | Max Error (W) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mean Baseline** | 2,782.44 | 2,127.87 | 7,624.60 | 4.3176 | +1,171.93 | -0.0242 | 268.58% | 157.56% | 224,952.13 |
| **MLP Arch A (n=256)** | 459.64 | 169.16 | 3,546.39 | 2.0082 | -310.32 | 0.7784 | 21.77% | 26.03% | 89,632.12 |
| **MLP Arch A (n=512)** | 448.82 | 188.69 | 3,291.21 | 1.8637 | -122.73 | 0.8092 | 27.42% | 25.42% | 84,572.00 |
| **MLP Arch A (n=1024)** | 437.40 | 200.41 | 2,763.84 | 1.5651 | -11.64 | 0.8654 | 31.82% | 24.77% | 73,636.93 |
| **MLP Arch A (n=2048)** | 448.55 | 211.10 | 2,806.18 | 1.5891 | -16.91 | 0.8613 | 32.68% | 25.40% | 74,724.45 |
| **MLP Arch B (n=256)** | 440.56 | 166.81 | 3,273.20 | 1.8535 | -285.16 | 0.8112 | 21.85% | 24.95% | 84,186.80 |
| **MLP Arch B (n=512)** | 447.30 | 206.47 | 2,789.08 | 1.5794 | -25.61 | 0.8630 | 32.39% | 25.33% | 73,996.87 |
| **MLP Arch B (n=1024)** | 409.50 | 155.91 | 2,886.62 | 1.6346 | -225.53 | 0.8532 | 22.27% | 23.19% | 76,079.90 |
| **MLP Arch B (n=2048)** | 425.33 | 166.78 | 2,787.08 | 1.5782 | -313.70 | 0.8631 | 22.88% | 24.09% | 74,153.05 |
| **System MLP (3 inputs)** | 456.68 | 182.29 | 2,639.43 | 1.4862 | -208.56 | 0.8786 | 25.84% | 25.72% | 69,447.82 |
| **LightGBM** | 367.07 | 149.19 | 2,253.57 | 1.2761 | -175.07 | 0.9105 | 20.69% | 20.79% | 77,372.66 |
| **Random Forest** | 389.39 | 156.30 | 2,732.86 | 1.5475 | -232.87 | 0.8684 | 20.58% | 22.05% | 72,974.93 |
| **1D CNN** | 447.15 | 234.77 | 2,588.07 | 1.4655 | -51.50 | 0.8820 | 32.10% | 25.32% | 70,973.74 |

### Metrics Glossary
*   **MAE (Mean Absolute Error)**: Average magnitude of the errors.
*   **MedAE (Median Absolute Error)**: Median of the errors (robust to skewed outliers).
*   **RMSE (Root Mean Squared Error)**: Standard metric penalizing larger errors.
*   **NRMSE (Normalized RMSE)**: RMSE normalized by the mean of the actual power (gives a relative performance scale).
*   **MBE (Mean Bias Error)**: Directional bias. A positive value means systematic overprediction, negative means underprediction.
*   **R² (Coefficient of Determination)**: Proportion of variance explained by features.
*   **MAPE (Mean Absolute Percentage Error)**: Average percentage error (susceptible to distortion near 0 W).
*   **WMAPE (Weighted MAPE)**: Weighted percentage error (more robust on skewed datasets).
*   **Max Error**: Worst-case prediction discrepancy (critical for power capacity safety boundaries).

## Organized Outputs
*   **Predictions CSVs**: Saved in [watt_prediction_results](file:///home/nikosthedev/Desktop/ECEDiTS/thesis_construction/watt_prediction_results).
*   **Model Weights/Dumps**: Saved in [models/](file:///home/nikosthedev/Desktop/ECEDiTS/thesis_construction/watt_prediction_results/models).