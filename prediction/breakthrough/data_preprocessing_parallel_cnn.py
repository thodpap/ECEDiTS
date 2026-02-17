"""
Data preprocessing for Parallel MLP architecture.

Architecture:
- 4 Parallel MLPs process resource requests + task/time info to predict ALLOCATED values:
  * MLP1: (mem_req, num_tasks, run_time) → predicts mem_alloc
  * MLP2: (num_cores_req, num_tasks, run_time) → predicts num_cores_alloc
  * MLP3: (num_gpus_req, num_tasks, run_time) → predicts num_gpus_alloc
  * MLP4: (num_nodes_req, num_tasks, run_time) → predicts num_nodes_alloc
- Each parallel MLP takes 3 inputs (requested_resource, num_tasks, run_time) and outputs single prediction
- Final MLP concatenates [4 MLP outputs, num_tasks, run_time, priority] → power_per_node_w

Columns used:
- Parallel MLP inputs: mem_req, num_cores_req, num_gpus_req, num_nodes_req, num_tasks, run_time
- Parallel MLP targets (ALLOCATED): mem_alloc, num_cores_alloc, num_gpus_alloc, num_nodes_alloc
- Final MLP auxiliary: num_tasks, run_time, priority (prediction inputs)
- Final target: node_power_consumption (reduced to mean per job)
"""

from typing import Tuple, Dict, List
import numpy as np
import pandas as pd
import re
from pathlib import Path
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import pickle
import os

from constants import NUMERIC_COLS, TARGET_RAW, TARGET_COL


class ParallelMLPDataPreprocessor:
    """
    Preprocessor for parallel MLP architecture.
    
    Handles:
    - Loading and cleaning data
    - Normalizing 4 parallel MLP inputs independently (each with num_tasks concatenated)
    - Preserving run_time and priority as auxiliary features for final MLP
    - Train/val/test splitting with chronological ordering
    - Saving and loading scalers for inference
    """
    
    # Features for each parallel MLP (simplified inputs)
    # Each MLP will predict the corresponding ALLOCATED value
    # Architecture: Each parallel MLP takes 3 inputs: [requested_resource, num_tasks, run_time]
    PARALLEL_MLP_INPUTS = {
        'mlp_mem': 'mem_req',             # Input: requested memory (+ num_tasks, run_time)
        'mlp_cores': 'num_cores_req',     # Input: requested cores (+ num_tasks, run_time)
        'mlp_gpus': 'num_gpus_req',       # Input: requested GPUs (+ num_tasks, run_time)
        'mlp_nodes': 'num_nodes_req',     # Input: requested nodes (+ num_tasks, run_time)
    }
    
    # Target values for each parallel MLP (ALLOCATED values to predict)
    PARALLEL_MLP_TARGETS = {
        'mlp_mem': 'mem_alloc',           # Target: actual allocated memory
        'mlp_cores': 'num_cores_alloc',   # Target: actual allocated cores
        'mlp_gpus': 'num_gpus_alloc',     # Target: actual allocated GPUs
        'mlp_nodes': 'num_nodes_alloc',   # Target: actual allocated nodes
    }
    
    # Auxiliary input to parallel MLPs (shared by all)
    PARALLEL_AUXILIARY = 'run_time'
    
    # Final auxiliary features to combine with MLP outputs
    FINAL_AUXILIARY_INPUTS = ['num_tasks', 'run_time', 'priority']
    
    # Target variable
    TARGET = TARGET_COL
    TARGET_RAW_COL = TARGET_RAW
    
    def __init__(self, data_path: str = None, random_seed: int = 42):
        """
        Initialize preprocessor.
        
        Args:
            data_path: Path to CSV or parquet file. Defaults to job_table.csv in datasets/
            random_seed: Random seed for reproducibility
        """
        self.random_seed = random_seed
        np.random.seed(random_seed)
        
        # Auto-detect data path if not provided
        if data_path is None:
            current_dir = Path(__file__).parent.parent
            data_path = current_dir / 'datasets' / 'job_table.csv'
        
        self.data_path = Path(data_path)
        
        # Scalers for each parallel MLP input (requested resources - independent scalers)
        self.scalers_mlp_inputs = {name: StandardScaler() for name in self.PARALLEL_MLP_INPUTS.keys()}
        
        # Scalers for each parallel MLP target (ALLOCATED values to predict)
        self.scalers_mlp_targets = {name: StandardScaler() for name in self.PARALLEL_MLP_TARGETS.keys()}
        
        # Scaler for num_tasks (shared by all MLPs in parallel inputs)
        self.scaler_num_tasks = StandardScaler()
        
        # Scaler for parallel auxiliary (run_time)
        self.scaler_parallel_auxiliary = StandardScaler()
        
        # Scaler for final auxiliary features
        self.scaler_final_auxiliary = StandardScaler()
        
        # Scaler for final target (power)
        self.scaler_target = StandardScaler()
        
        # Store column names for reference
        self.mlp_input_cols = list(self.PARALLEL_MLP_INPUTS.values())
        self.mlp_target_cols = list(self.PARALLEL_MLP_TARGETS.values())
        
    def _load_data(self) -> pd.DataFrame:
        """Load data from CSV or parquet file."""
        print(f"📂 Loading data from {self.data_path}...")
        
        if self.data_path.suffix == '.csv':
            df = pd.read_csv(self.data_path)
        elif self.data_path.suffix == '.parquet':
            df = pd.read_parquet(self.data_path)
        else:
            raise ValueError(f"Unsupported file format: {self.data_path.suffix}")
        
        print(f"   Loaded {len(df)} records with {len(df.columns)} columns")
        return df
    
    def _reduce_power(self, x) -> float:
        """
        Convert power consumption string "[val1, val2, ...]" to mean float.
        Handles string representations of lists or numeric values.
        """
        if isinstance(x, str) and x.startswith("["):
            try:
                # Remove brackets, commas, extract numbers
                vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
            except (ValueError, TypeError):
                vals = np.array([])
            return np.nan if vals.size == 0 else float(np.mean(vals))
        
        return np.nan if pd.isna(x) else float(x)
    
    def _clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Clean and validate data.
        
        Returns:
            Cleaned DataFrame
        """
        print("🧹 Cleaning data...")
        
        # Check required columns
        required_cols = (
            list(self.PARALLEL_MLP_INPUTS.values()) +          # Requested values (inputs)
            list(self.PARALLEL_MLP_TARGETS.values()) +         # Allocated values (targets for MLPs)
            [self.PARALLEL_AUXILIARY] +                        # num_tasks
            self.FINAL_AUXILIARY_INPUTS +                      # num_tasks, run_time, priority
            [self.TARGET_RAW_COL, 'start_time']               # Power target and time
        )
        missing = set(required_cols) - set(df.columns)
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}")
        
        # Reduce target power column (list to mean)
        print(f"   Reducing {self.TARGET_RAW_COL}: converting list power values to mean...")
        df[self.TARGET_RAW_COL] = df[self.TARGET_RAW_COL].apply(self._reduce_power)
        
        # Create target column
        df[self.TARGET] = df[self.TARGET_RAW_COL]
        print(f"   Target stats: min={df[self.TARGET].min():.2f}, "
              f"mean={df[self.TARGET].mean():.2f}, max={df[self.TARGET].max():.2f}")
        
        # Drop rows with missing values in required columns
        df_clean = df.dropna(subset=required_cols)
        dropped = len(df) - len(df_clean)
        if dropped > 0:
            print(f"   Dropped {dropped} rows with missing values")
        
        # Sort by start_time (chronological ordering)
        print("   Sorting chronologically...")
        df_clean['start_time'] = pd.to_datetime(df_clean['start_time'])
        df_clean = df_clean.sort_values('start_time').reset_index(drop=True)
        print(f"   Time range: {df_clean['start_time'].min()} to {df_clean['start_time'].max()}")
        
        return df_clean
    
    def _split_data(
        self,
        df: pd.DataFrame,
        train_fraction: float = 0.6,
        val_fraction: float = 0.2,
        test_fraction: float = 0.2,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Chronological split: train | validation | test.
        
        Args:
            df: Cleaned DataFrame
            train_fraction: Fraction for training set
            val_fraction: Fraction for validation set
            test_fraction: Fraction for test set
        
        Returns:
            Tuple of (train_df, val_df, test_df)
        """
        assert abs((train_fraction + val_fraction + test_fraction) - 1.0) < 1e-6, \
            "Fractions must sum to 1.0"
        
        print(f"📊 Chronological split: train {train_fraction:.1%} | val {val_fraction:.1%} | test {test_fraction:.1%}")
        
        n_total = len(df)
        n_train = int(n_total * train_fraction)
        n_val = int(n_total * (train_fraction + val_fraction))
        
        train_df = df.iloc[:n_train].copy()
        val_df = df.iloc[n_train:n_val].copy()
        test_df = df.iloc[n_val:].copy()
        
        print(f"   Train: {len(train_df)} samples | "
              f"Val: {len(val_df)} samples | "
              f"Test: {len(test_df)} samples")
        print(f"   Train time: {train_df['start_time'].min()} to {train_df['start_time'].max()}")
        print(f"   Val time:   {val_df['start_time'].min()} to {val_df['start_time'].max()}")
        print(f"   Test time:  {test_df['start_time'].min()} to {test_df['start_time'].max()}")
        
        return train_df, val_df, test_df
    
    def _fit_scalers(self, train_df: pd.DataFrame) -> None:
        """Fit all scalers on training data."""
        print("🔧 Fitting scalers on training data...")
        
        # Fit scalers for each parallel MLP INPUT (requested resources)
        print("   MLP Inputs (Requested resources + num_tasks + run_time):")
        for mlp_name, col_name in self.PARALLEL_MLP_INPUTS.items():
            self.scalers_mlp_inputs[mlp_name].fit(train_df[[col_name]])
            stats = train_df[col_name].describe()
            print(f"      {mlp_name:12s} ({col_name:15s}): "
                  f"min={stats['min']:.2e}, mean={stats['mean']:.2e}, max={stats['max']:.2e}")
        
        # Fit scaler for num_tasks (used by all MLPs)
        self.scaler_num_tasks.fit(train_df[['num_tasks']])
        stats = train_df['num_tasks'].describe()
        print(f"      {'num_tasks':12s} ({'num_tasks':15s}): "
              f"min={stats['min']:.2e}, mean={stats['mean']:.2e}, max={stats['max']:.2e}")
        
        # Fit scalers for each parallel MLP TARGET (allocated values)
        print("   MLP Targets (Allocated to predict):")
        for mlp_name, col_name in self.PARALLEL_MLP_TARGETS.items():
            self.scalers_mlp_targets[mlp_name].fit(train_df[[col_name]])
            stats = train_df[col_name].describe()
            print(f"      {mlp_name:12s} ({col_name:15s}): "
                  f"min={stats['min']:.2e}, mean={stats['mean']:.2e}, max={stats['max']:.2e}")
        
        # Fit scaler for parallel auxiliary (run_time)
        print("   Parallel Auxiliary (run_time):")
        self.scaler_parallel_auxiliary.fit(train_df[[self.PARALLEL_AUXILIARY]])
        stats = train_df[self.PARALLEL_AUXILIARY].describe()
        print(f"      parallel_aux ({self.PARALLEL_AUXILIARY:15s}): "
              f"min={stats['min']:.2e}, mean={stats['mean']:.2e}, max={stats['max']:.2e}")
        
        # Fit scaler for final auxiliary features
        print("   Final Auxiliary Features (num_tasks, run_time):")
        self.scaler_final_auxiliary.fit(train_df[self.FINAL_AUXILIARY_INPUTS])
        for col in self.FINAL_AUXILIARY_INPUTS:
            stats = train_df[col].describe()
            print(f"      final_aux    ({col:15s}): "
                  f"min={stats['min']:.2e}, mean={stats['mean']:.2e}, max={stats['max']:.2e}")
        
        # Fit scaler for target
        self.scaler_target.fit(train_df[[self.TARGET]])
        stats = train_df[self.TARGET].describe()
        print(f"   Final Target (Power):")
        print(f"      target       ({self.TARGET:15s}): "
              f"min={stats['min']:.2e}, mean={stats['mean']:.2e}, max={stats['max']:.2e}")
    
    def _prepare_parallel_mlp_inputs(self, df: pd.DataFrame) -> Dict[str, np.ndarray]:
        """
        Prepare normalized INPUTS for each parallel MLP.
        Each MLP takes 3 inputs: [requested_resource, num_tasks, run_time]
        
        Args:
            df: DataFrame with raw features
        
        Returns:
            Dictionary with keys 'mlp_mem', 'mlp_cores', 'mlp_gpus', 'mlp_nodes'
            Each value is a (n_samples, 3) normalized array [requested_resource, num_tasks, run_time]
        """
        parallel_inputs = {}
        # Get scaled num_tasks (shared by all MLPs)
        scaled_tasks = self.scaler_num_tasks.transform(df[['num_tasks']]).astype(np.float32)
        # Get scaled run_time
        scaled_run_time = self.scaler_parallel_auxiliary.transform(df[['run_time']]).astype(np.float32)
        
        # Scale each requested resource and combine with num_tasks and run_time
        for mlp_name, col_name in self.PARALLEL_MLP_INPUTS.items():
            # Scale the requested resource
            scaled_resource = self.scalers_mlp_inputs[mlp_name].transform(df[[col_name]]).astype(np.float32)
            # Concatenate: [requested_resource, num_tasks, run_time]
            parallel_inputs[mlp_name] = np.hstack([scaled_resource, scaled_tasks, scaled_run_time])  # Shape: (n_samples, 3)
        
        return parallel_inputs
    
    def _prepare_parallel_mlp_targets(self, df: pd.DataFrame) -> Dict[str, np.ndarray]:
        """
        Prepare normalized TARGETS for each parallel MLP (ALLOCATED values).
        These are what each MLP is trained to predict.
        
        Args:
            df: DataFrame with raw features
        
        Returns:
            Dictionary with keys 'mlp_mem', 'mlp_cores', 'mlp_gpus', 'mlp_nodes'
            Each value is a (n_samples,) normalized array of targets
        """
        parallel_targets = {}
        for mlp_name, col_name in self.PARALLEL_MLP_TARGETS.items():
            # Scale individual target (allocated value)
            scaled = self.scalers_mlp_targets[mlp_name].transform(df[[col_name]]).astype(np.float32).ravel()
            parallel_targets[mlp_name] = scaled  # Shape: (n_samples,)
        
        return parallel_targets
    
    def _prepare_auxiliary_inputs(self, df: pd.DataFrame) -> np.ndarray:
        """
        Prepare normalized final auxiliary inputs [num_tasks, run_time, priority].
        
        Args:
            df: DataFrame with raw features
        
        Returns:
            Array of shape (n_samples, 3) with scaled [num_tasks, run_time, priority]
        """
        auxiliary = self.scaler_final_auxiliary.transform(df[self.FINAL_AUXILIARY_INPUTS]).astype(np.float32)
        return auxiliary  # Shape: (n_samples, 3)
    
    def _prepare_targets(self, df: pd.DataFrame) -> np.ndarray:
        """
        Prepare normalized target.
        
        Args:
            df: DataFrame with target column
        
        Returns:
            Array of shape (n_samples,) with scaled targets
        """
        targets = self.scaler_target.transform(df[[self.TARGET]]).astype(np.float32).ravel()
        return targets
    
    def preprocess(
        self,
        train_fraction: float = 0.6,
        val_fraction: float = 0.2,
        test_fraction: float = 0.2,
    ) -> Dict:
        """
        Full preprocessing pipeline.
        
        Args:
            train_fraction: Fraction of data for training
            val_fraction: Fraction of data for validation
            test_fraction: Fraction of data for testing
        
        Returns:
            Dictionary containing:
            {
                'train': {
                    'parallel_inputs': dict of np.ndarray,
                    'auxiliary_inputs': np.ndarray,
                    'targets': np.ndarray,
                },
                'val': {...},
                'test': {...},
                'scalers': {
                    'cnn': dict of scalers,
                    'auxiliary': scaler,
                    'target': scaler,
                },
                'metadata': {
                    'n_samples': dict of counts,
                    'cnn_input_cols': list,
                    'auxiliary_input_cols': list,
                }
            }
        """
        print("\n" + "="*70)
        print("PARALLEL MLP DATA PREPROCESSING")
        print("="*70)
        
        # 1. Load data
        df = self._load_data()
        
        # 2. Clean data
        df = self._clean_data(df)
        
        # 3. Split chronologically
        train_df, val_df, test_df = self._split_data(
            df,
            train_fraction=train_fraction,
            val_fraction=val_fraction,
            test_fraction=test_fraction,
        )
        
        # 4. Fit scalers on training data
        self._fit_scalers(train_df)
        
        # 5. Prepare datasets
        print("\n📦 Preparing datasets...")
        datasets = {}
        
        for split_name, split_df in [('train', train_df), ('val', val_df), ('test', test_df)]:
            datasets[split_name] = {
                'parallel_inputs': self._prepare_parallel_mlp_inputs(split_df),      # requested_resource, num_tasks, run_time
                'parallel_targets': self._prepare_parallel_mlp_targets(split_df),    # Allocated values (MLP targets)
                'auxiliary_inputs': self._prepare_auxiliary_inputs(split_df),        # num_tasks, run_time, priority
                'final_targets': self._prepare_targets(split_df),                    # Power prediction target
            }
            print(f"   {split_name}: parallel inputs (n={len(split_df)}, 3), "
                  f"parallel targets (4 outputs), "
                  f"auxiliary = ({len(split_df)}, 3), final targets = ({len(split_df)},)")
        
        result = {
            'train': datasets['train'],
            'val': datasets['val'],
            'test': datasets['test'],
            'scalers': {
                'mlp_inputs': self.scalers_mlp_inputs,
                'mlp_targets': self.scalers_mlp_targets,
                'auxiliary': self.scaler_final_auxiliary,
                'final_target': self.scaler_target,
            },
            'metadata': {
                'n_samples': {
                    'train': len(train_df),
                    'val': len(val_df),
                    'test': len(test_df),
                },
                'mlp_input_cols': self.mlp_input_cols,             # Requested values
                'mlp_target_cols': self.mlp_target_cols,           # Allocated values
                'auxiliary_input_cols': self.FINAL_AUXILIARY_INPUTS,  # num_tasks, run_time, priority
                'final_target_col': self.TARGET,                   # Power prediction
            }
        }
        
        print("\n" + "="*70)
        print("✅ Preprocessing complete!")
        print("="*70 + "\n")
        
        return result
    
    def save_scalers(self, output_dir: str = './') -> None:
        """Save scalers to disk for later use in inference."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"💾 Saving scalers to {output_dir}...")
        
        # Save MLP input scalers (requested resources)
        for mlp_name, scaler in self.scalers_mlp_inputs.items():
            path = output_dir / f"scaler_mlp_input_{mlp_name}.pkl"
            with open(path, 'wb') as f:
                pickle.dump(scaler, f)
            print(f"   Saved: {path}")
        
        # Save num_tasks scaler (shared by all MLPs)
        path = output_dir / 'scaler_num_tasks.pkl'
        with open(path, 'wb') as f:
            pickle.dump(self.scaler_num_tasks, f)
        print(f"   Saved: {path}")
        
        # Save MLP target scalers (allocated values)
        for mlp_name, scaler in self.scalers_mlp_targets.items():
            path = output_dir / f"scaler_mlp_target_{mlp_name}.pkl"
            with open(path, 'wb') as f:
                pickle.dump(scaler, f)
            print(f"   Saved: {path}")
        
        # Save parallel auxiliary scaler (run_time)
        path = output_dir / 'scaler_parallel_auxiliary.pkl'
        with open(path, 'wb') as f:
            pickle.dump(self.scaler_parallel_auxiliary, f)
        print(f"   Saved: {path}")
        
        # Save final auxiliary scaler
        path = output_dir / 'scaler_final_auxiliary.pkl'
        with open(path, 'wb') as f:
            pickle.dump(self.scaler_final_auxiliary, f)
        print(f"   Saved: {path}")
        
        # Save target scaler (power)
        path = output_dir / 'scaler_final_target.pkl'
        with open(path, 'wb') as f:
            pickle.dump(self.scaler_target, f)
        print(f"   Saved: {path}")
    
    @staticmethod
    def load_scalers(output_dir: str = './') -> Dict:
        """Load scalers from disk."""
        output_dir = Path(output_dir)
        
        print(f"📂 Loading scalers from {output_dir}...")
        
        # Load MLP input scalers (requested resources)
        scalers_mlp_inputs = {}
        for mlp_name in ['mlp_mem', 'mlp_cores', 'mlp_gpus', 'mlp_nodes']:
            path = output_dir / f"scaler_mlp_input_{mlp_name}.pkl"
            with open(path, 'rb') as f:
                scalers_mlp_inputs[mlp_name] = pickle.load(f)
        
        # Load num_tasks scaler
        path = output_dir / 'scaler_num_tasks.pkl'
        with open(path, 'rb') as f:
            scaler_num_tasks = pickle.load(f)
        
        # Load MLP target scalers
        scalers_mlp_targets = {}
        for mlp_name in ['mlp_mem', 'mlp_cores', 'mlp_gpus', 'mlp_nodes']:
            path = output_dir / f"scaler_mlp_target_{mlp_name}.pkl"
            with open(path, 'rb') as f:
                scalers_mlp_targets[mlp_name] = pickle.load(f)
        
        # Load parallel auxiliary scaler (run_time)
        path = output_dir / 'scaler_parallel_auxiliary.pkl'
        with open(path, 'rb') as f:
            scaler_parallel_auxiliary = pickle.load(f)
        
        # Load final auxiliary scaler
        path = output_dir / 'scaler_final_auxiliary.pkl'
        with open(path, 'rb') as f:
            scaler_final_auxiliary = pickle.load(f)
        
        # Load target scaler
        path = output_dir / 'scaler_final_target.pkl'
        with open(path, 'rb') as f:
            scaler_final_target = pickle.load(f)
        
        return {
            'mlp_inputs': scalers_mlp_inputs,
            'num_tasks': scaler_num_tasks,
            'mlp_targets': scalers_mlp_targets,
            'parallel_auxiliary': scaler_parallel_auxiliary,
            'final_auxiliary': scaler_final_auxiliary,
            'final_target': scaler_final_target,
        }


def main():
    """Example usage."""
    # Initialize preprocessor
    preprocessor = ParallelMLPDataPreprocessor()
    
    # Run full preprocessing
    data = preprocessor.preprocess(
        train_fraction=0.6,
        val_fraction=0.2,
        test_fraction=0.2,
    )
    
    # Print data structure
    print("\n📊 Data Structure:")
    print(f"\nTraining Set:")
    print(f"  Parallel inputs (REQUESTED values):")
    for mlp_name, arr in data['train']['parallel_inputs'].items():
        print(f"    {mlp_name}: {arr.shape}")
    print(f"  Parallel targets (ALLOCATED values to predict):")
    for mlp_name, arr in data['train']['parallel_targets'].items():
        print(f"    {mlp_name}: {arr.shape}")
    print(f"  Auxiliary inputs: {data['train']['auxiliary_inputs'].shape}")
    print(f"  Final targets (power): {data['train']['final_targets'].shape}")
    
    print(f"\nValidation Set:")
    print(f"  Parallel inputs (REQUESTED values):")
    for mlp_name, arr in data['val']['parallel_inputs'].items():
        print(f"    {mlp_name}: {arr.shape}")
    print(f"  Parallel targets (ALLOCATED values):")
    for mlp_name, arr in data['val']['parallel_targets'].items():
        print(f"    {mlp_name}: {arr.shape}")
    print(f"  Auxiliary inputs: {data['val']['auxiliary_inputs'].shape}")
    print(f"  Final targets (power): {data['val']['final_targets'].shape}")
    
    print(f"\nTest Set:")
    print(f"  Parallel inputs (REQUESTED values):")
    for mlp_name, arr in data['test']['parallel_inputs'].items():
        print(f"    {mlp_name}: {arr.shape}")
    print(f"  Parallel targets (ALLOCATED values):")
    for mlp_name, arr in data['test']['parallel_targets'].items():
        print(f"    {mlp_name}: {arr.shape}")
    print(f"  Auxiliary inputs: {data['test']['auxiliary_inputs'].shape}")
    print(f"  Final targets (power): {data['test']['final_targets'].shape}")
    
    # Save scalers for later use
    preprocessor.save_scalers('./scalers/')
    
    # Example: Load and use scalers
    # loaded_scalers = ParallelMLPDataPreprocessor.load_scalers('./scalers/')


if __name__ == '__main__':
    main()
