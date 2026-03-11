# Categorical User ID Encoding

## Overview
User IDs are now encoded as **categorical** features instead of raw numeric values. This allows the MLP to learn independent per-user power profiles without forcing a linear relationship on arbitrary user IDs.

## What Changed

### 1. `constants.py`
- Moved `user_id` from `NUMERIC_COLS` to new `CATEGORICAL_COLS` list
- User ID is now treated as a label/category, not a numeric value

### 2. `dataset_transformation.py`
- Added `_encode_categorical_user_id()` function to one-hot encode user_id
- Automatically handles unknown users by mapping them to an `"unknown"` category
- During training: fits on unique users in training set
- During inference: any new user not in training set → `"user_unknown"` column is activated

### 3. `mlp_power_prediction.py` (training)
- Bundle now saves `known_users` list from training data
- User ID features are included in the input vectors

### 4. `inference.py` (prediction)
- Automatically uses `known_users` from saved bundle
- Unknown users get the learned "unknown user" behavior

## How It Works

### Training
```
Input: user_id=5, cores=128, nodes=12, ...
↓
user_id → one-hot encode with known users: [0, 1, 0, ..., 0]  (user_5 column)
         (if not found: [0, 0, 0, ..., 1])  (user_unknown column)
+
numeric features → normalize with StandardScaler
↓
Combined feature vector fed to MLP
```

### Inference on New Data
- If user exists in training: encodes with their specific one-hot column
- If user is new/unknown: activates the `user_unknown` column
- MLP predicts using the learned "unknown user" pattern

## Benefits

✅ **Better modeling** – each user's profile is independent (not forced linear)  
✅ **Graceful unknown handling** – new users don't break; they get a sensible default  
✅ **No manual encoding needed** – automatic during training and inference  

## Example

```python
# Training with 100 unique users → 101 user features
#  user_1, user_2, ..., user_100, user_unknown

# Test data with a new user_999 → still 101 features
#  all user_* columns = 0, user_unknown = 1
```

## Commands

### Train with new categorical encoding
```bash
python mlp_power_prediction.py --csv ../datasets/job_table.csv --target_scaling
```

### Infer on new data with unknown users
```bash
python inference.py --csv ../datasets/test_split.csv
```
The model will seamlessly handle any new user IDs.

## Files to Know

- `constants.py` – Feature column definitions
- `dataset_transformation.py` – Data preprocessing & categorical encoding
- `mlp_power_prediction.py` – Training script
- `inference.py` – Inference/prediction script
- `mlp_power_predictor.pth` – Saved model bundle (includes `known_users`)
