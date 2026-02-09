#!/usr/bin/env python3
"""
Categorization program: Split job_table.csv into separate CSVs by power consumption regions.
Each output CSV contains only jobs within a specific power range.
"""

import pandas as pd
import numpy as np
import re
import os
import sys
from pathlib import Path

# Add mlp_approach to path to import constants
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'mlp_approach'))
from constants import TARGET_RAW


def _reduce_power(x):
    """Helper: convert "[1, 2, …]" strings → mean(float) or keep numeric."""
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)


def categorize_jobs(input_csv, output_dir=None):
    """
    Load job_table.csv, categorize by power consumption, and export to separate CSVs.
    
    Args:
        input_csv (str): Path to job_table.csv
        output_dir (str): Directory to save categorized CSVs. If None, creates 'categorized_jobs/'
    """
    
    # Set output directory (defaults to datasets/)
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), '..', 'datasets')
    
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"\n{'='*70}")
    print("LOADING DATASET")
    print(f"{'='*70}")
    
    # Load dataset
    df = pd.read_csv(input_csv)
    print(f"✓ Loaded {len(df)} jobs from {input_csv}")
    
    # Apply power reduction (calculate mean of power lists)
    print(f"\n{'='*70}")
    print("PROCESSING POWER VALUES")
    print(f"{'='*70}")
    print("∅ Converting power list strings to mean values...")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    
    # Remove NaN values
    initial_count = len(df)
    df = df.dropna(subset=[TARGET_RAW])
    removed = initial_count - len(df)
    if removed > 0:
        print(f"⚠ Removed {removed} rows with NaN power values")
    print(f"✓ Processing complete. {len(df)} valid jobs remaining")
    
    # Define power regions with descriptive names (fine-grained)
    regions = [
        (0, 500, "0_to_500W"),
        (500, 650, "500W_to_650W"),
        (650, 800, "650W_to_800W"),
        (800, 1000, "800W_to_1kW"),
        (1000, 2500, "1k_to_2500W"),
        (2500, 5000, "2500W_to_5kW"),
        (5000, 10000, "5k_to_10kW"),
        (10000, 15000, "10k_to_15kW"),
        (15000, 25000, "15k_to_25kW"),
        (25000, 35000, "25k_to_35kW"),
        (35000, 50000, "35k_to_50kW"),
        (50000, 75000, "50k_to_75kW"),
        (75000, 100000, "75k_to_100kW"),
        (100000, 200000, "100k_to_200kW"),
        (200000, float('inf'), "200kW_and_above"),
    ]
    
    # Categorize and export
    print(f"\n{'='*70}")
    print("CATEGORIZING AND EXPORTING")
    print(f"{'='*70}")
    
    total_exported = 0
    
    for start, end, region_name in regions:
        if end == float('inf'):
            mask = df[TARGET_RAW] >= start
            range_str = f"{start/1000:.0f} kW - ∞"
        else:
            mask = (df[TARGET_RAW] >= start) & (df[TARGET_RAW] < end)
            range_str = f"{start/1000:.0f} kW - {end/1000:.0f} kW"
        
        category_df = df[mask].copy()
        count = len(category_df)
        total_exported += count
        
        # Export to CSV
        output_file = os.path.join(output_dir, f"jobs_{region_name}.csv")
        category_df.to_csv(output_file, index=False)
        
        print(f"✓ [{range_str:20s}] {count:>7} jobs → {output_file}")
    
    # Summary statistics
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    print(f"Total jobs exported: {total_exported}")
    print(f"Power range: {df[TARGET_RAW].min():.2f} W - {df[TARGET_RAW].max():.2f} W")
    print(f"Mean power: {df[TARGET_RAW].mean():.2f} W")
    print(f"Median power: {df[TARGET_RAW].median():.2f} W")
    print(f"Std dev: {df[TARGET_RAW].std():.2f} W")
    print(f"\nAll categorized files saved to: {os.path.abspath(output_dir)}")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Categorize jobs by power consumption into separate CSV files"
    )
    parser.add_argument(
        "--input",
        default=os.path.join(os.path.dirname(__file__), '..', 'datasets', 'job_table.csv'),
        help="Path to input CSV file"
    )
    parser.add_argument(
        "--output",
        default=os.path.join(os.path.dirname(__file__), '..', 'datasets'),
        help="Output directory for categorized CSVs"
    )
    
    args = parser.parse_args()
    
    categorize_jobs(args.input, args.output)
