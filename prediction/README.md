# PM100 Power Prediction Playground

![Status](https://img.shields.io/badge/status-research-blue)
![Task](https://img.shields.io/badge/task-regression-orange)
![Dataset](https://img.shields.io/badge/dataset-PM100-green)

This folder contains multiple strategies for estimating the **average watts consumed by a job** based on job demands (for example: requested RAM, requested nodes, and related scheduling metadata).

## Contents
- [Dataset setup](#dataset-setup)
- [What each folder does](#what-each-folder-does)
- [How to run models](#how-to-run-models)
- [Notes](#notes)

## Dataset setup
Before running any model:

1. Download the PM100 parquet dataset from Zenodo:
	https://zenodo.org/records/10127767
2. Go to `datasets/` and run `par_to_csv.py` to convert parquet to CSV.
3. Keep the produced CSV file inside `datasets/`.

```bash
# Example (adjust paths/arguments based on the script)
cd prediction/datasets
python3 par_to_csv.py
```

## What each folder does
- `papers_and_data/`: papers and references used during research and experimentation.
- `datasets/`: data files and conversion utilities.
- `analyzing_tools_for_datasets/`: scripts for studying PM100 quality issues and inconsistencies.
- Other approach folders (for example `mlp_approach/`, `gnn_approach/`, `cnn_approach/`, `lightgbm_approach/`): different modeling pipelines for the same regression task.

<details>
<summary><strong>Quick view of the workflow</strong></summary>

1. Prepare dataset (`datasets/`).
2. Inspect data quality (`analyzing_tools_for_datasets/`).
3. Train or infer with one modeling approach.
4. Compare errors and iterate on features/hyperparameters.

</details>

## How to run models
In each approach folder:

1. Open the script that contains `prediction` in its filename.
2. Use the command shown in the comment block at the top of that script.
3. Optionally tweak parameters to experiment with performance and error.

## Notes
- The `unused/` folder can be ignored.
- Some PM100 jobs have missing or weakly informative columns, which can explain part of the observed inconsistencies in predictions.