#!/usr/bin/env python3
"""Calculate average percentage error from future_predictions CSVs"""

import pandas as pd
import numpy as np
from pathlib import Path
import glob
import argparse

# Power ranges from MineLoss function
POWER_RANGES = [
    (0, 10000, "green (0-10kW)"),
    (10000, 25000, "yellow (10-25kW)"),
    (25000, 50000, "orange (25-50kW)"),
    (50000, 100000, "red (50-100kW)"),
    (100000, float('inf'), "purple (100kW+)"),
]

def categorize_by_power_range(y_true):
    """Categorize samples by MineLoss power ranges"""
    categories = pd.cut(y_true, bins=[0, 10000, 25000, 50000, 100000, float('inf')],
                        labels=["green (0-10kW)", "yellow (10-25kW)", "orange (25-50kW)", 
                               "red (50-100kW)", "purple (100kW+)"],
                        right=False)
    return categories

def get_available_csvs():
    """Get list of available CSV files"""
    csv_files = sorted(glob.glob('future_predictions_with_errors*.csv'))
    return csv_files

def process_csv(csv_file):
    """Process a single CSV file and return stats"""
    df = pd.read_csv(csv_file)
    dataset_name = Path(csv_file).stem.replace('future_predictions_with_errors_', '').replace('future_predictions_with_errors', 'default')
    
    # Categorize by MineLoss power ranges
    df['power_range'] = categorize_by_power_range(df['y_true'])
    
    # Calculate overall statistics
    avg_pct_error = df['pct_error'].mean()
    median_pct_error = df['pct_error'].median()
    std_pct_error = df['pct_error'].std()
    min_pct_error = df['pct_error'].min()
    max_pct_error = df['pct_error'].max()
    
    return df, dataset_name, {
        'samples': len(df),
        'avg': avg_pct_error,
        'median': median_pct_error,
        'std': std_pct_error,
        'min': min_pct_error,
        'max': max_pct_error,
    }

def print_dataset_analysis(csv_file, df, dataset_name, stats):
    """Print detailed analysis for a single dataset"""
    print(f"\n{'=' * 100}")
    print(f"DATASET: {dataset_name}")
    print(f"File: {csv_file}")
    print(f"{'=' * 100}")
    print(f"Total samples: {stats['samples']:,}")
    print(f"\nOverall Statistics:")
    print(f"  Average Percentage Error: {stats['avg']:.2f}%")
    print(f"  Median Percentage Error: {stats['median']:.2f}%")
    print(f"  Std Dev: {stats['std']:.2f}%")
    print(f"  Min: {stats['min']:.2f}%")
    print(f"  Max: {stats['max']:.2f}%")
    
    # Calculate statistics by MineLoss power ranges
    print(f"\nError Statistics by MineLoss Power Ranges:")
    print("-" * 100)
    print(f"{'Power Range':<20} {'Samples':>12} {'Avg Error':>12} {'Median':>12} {'Std Dev':>12} {'Min':>12} {'Max':>12}")
    print("-" * 100)
    
    for range_name in ["green (0-10kW)", "yellow (10-25kW)", "orange (25-50kW)", 
                      "red (50-100kW)", "purple (100kW+)"]:
        range_data = df[df['power_range'] == range_name]
        
        if len(range_data) > 0:
            count = len(range_data)
            avg_error = range_data['pct_error'].mean()
            median_error = range_data['pct_error'].median()
            std_error = range_data['pct_error'].std()
            min_error = range_data['pct_error'].min()
            max_error = range_data['pct_error'].max()
            
            print(f"{range_name:<20} {count:>12,} {avg_error:>11.2f}% {median_error:>11.2f}% {std_error:>11.2f}% {min_error:>11.2f}% {max_error:>11.2f}%")
    
    print("-" * 100)

def interactive_menu(csv_files):
    """Interactive menu to select CSV files"""
    while True:
        print("\n" + "=" * 100)
        print("AVAILABLE PREDICTION FILES")
        print("=" * 100)
        for i, csv_file in enumerate(csv_files, 1):
            dataset_name = Path(csv_file).stem.replace('future_predictions_with_errors_', '').replace('future_predictions_with_errors', 'default')
            print(f"{i}. {dataset_name:<30} ({csv_file})")
        
        print(f"{len(csv_files) + 1}. ALL FILES")
        print(f"{len(csv_files) + 2}. EXIT")
        
        try:
            choice = input("\nSelect file(s) to analyze (enter number or comma-separated numbers): ").strip()
            
            if choice == str(len(csv_files) + 2):
                print("\n✅ Exiting...")
                break
            
            if choice == str(len(csv_files) + 1):
                selected_files = csv_files
            else:
                indices = [int(x.strip()) - 1 for x in choice.split(',')]
                if any(i < 0 or i >= len(csv_files) for i in indices):
                    print("⚠ Invalid selection. Please try again.")
                    continue
                selected_files = [csv_files[i] for i in indices]
            
            # Process selected files
            print("\n" + "=" * 100)
            print(f"FOUND {len(selected_files)} FILE(S)")
            print("=" * 100)
            for f in selected_files:
                print(f"  • {f}")
            
            all_data = []
            file_stats = []
            
            for csv_file in selected_files:
                try:
                    df, dataset_name, stats = process_csv(csv_file)
                    file_stats.append({
                        'dataset': dataset_name,
                        'file': csv_file,
                        **stats,
                    })
                    all_data.append(df)
                    print_dataset_analysis(csv_file, df, dataset_name, stats)
                except Exception as e:
                    print(f"\n⚠ Error reading {csv_file}: {e}")
            
            # Print summary if multiple files selected
            if len(selected_files) > 1:
                print(f"\n{'=' * 100}")
                print("SUMMARY COMPARISON")
                print("=" * 100)
                
                summary_df = pd.DataFrame(file_stats)
                print(f"\n{'Dataset':<25} {'Samples':>12} {'Avg Error':>12} {'Median':>12} {'Std Dev':>12}")
                print("-" * 100)
                for _, row in summary_df.iterrows():
                    print(f"{row['dataset']:<25} {row['samples']:>12,} {row['avg']:>11.2f}% {row['median']:>11.2f}% {row['std']:>11.2f}%")
                
                # Combined statistics
                print(f"\n{'=' * 100}")
                print("COMBINED STATISTICS (SELECTED FILES)")
                print("=" * 100)
                
                combined_df = pd.concat(all_data, ignore_index=True)
                total_samples = len(combined_df)
                avg_all = combined_df['pct_error'].mean()
                median_all = combined_df['pct_error'].median()
                std_all = combined_df['pct_error'].std()
                min_all = combined_df['pct_error'].min()
                max_all = combined_df['pct_error'].max()
                
                print(f"\nOverall:")
                print(f"  Total samples: {total_samples:,}")
                print(f"  Average Percentage Error: {avg_all:.2f}%")
                print(f"  Median Percentage Error: {median_all:.2f}%")
                print(f"  Std Dev: {std_all:.2f}%")
                print(f"  Min: {min_all:.2f}%")
                print(f"  Max: {max_all:.2f}%")
                
                print(f"\nCombined Statistics by MineLoss Power Ranges:")
                print("-" * 100)
                print(f"{'Power Range':<20} {'Samples':>12} {'Avg Error':>12} {'Median':>12} {'Std Dev':>12} {'Min':>12} {'Max':>12}")
                print("-" * 100)
                
                for range_name in ["green (0-10kW)", "yellow (10-25kW)", "orange (25-50kW)", 
                                  "red (50-100kW)", "purple (100kW+)"]:
                    range_data = combined_df[combined_df['power_range'] == range_name]
                    
                    if len(range_data) > 0:
                        count = len(range_data)
                        avg_error = range_data['pct_error'].mean()
                        median_error = range_data['pct_error'].median()
                        std_error = range_data['pct_error'].std()
                        min_error = range_data['pct_error'].min()
                        max_error = range_data['pct_error'].max()
                        
                        print(f"{range_name:<20} {count:>12,} {avg_error:>11.2f}% {median_error:>11.2f}% {std_error:>11.2f}% {min_error:>11.2f}% {max_error:>11.2f}%")
            
            print("\n✅ Analysis complete!")
            
            again = input("\nAnalyze another file? (y/n): ").strip().lower()
            if again != 'y':
                break
        
        except ValueError:
            print("⚠ Invalid input. Please enter valid numbers.")
        except KeyboardInterrupt:
            print("\n\n✅ Exiting...")
            break
        except Exception as e:
            print(f"⚠ Error: {e}")

def main():
    parser = argparse.ArgumentParser(description="Analyze prediction errors from CSV files")
    parser.add_argument("--file", "-f", type=str, help="Specific CSV file to analyze (optional)")
    parser.add_argument("--all", "-a", action="store_true", help="Analyze all available files")
    
    args = parser.parse_args()
    
    csv_files = get_available_csvs()
    
    if not csv_files:
        print("⚠ No future_predictions_with_errors*.csv files found!")
        exit(1)
    
    # If --file is specified, analyze that specific file
    if args.file:
        if args.file in csv_files:
            df, dataset_name, stats = process_csv(args.file)
            print_dataset_analysis(args.file, df, dataset_name, stats)
            print("\n✅ Analysis complete!")
        else:
            print(f"⚠ File {args.file} not found!")
            print(f"Available files: {', '.join(csv_files)}")
    
    # If --all is specified, analyze all files
    elif args.all:
        all_data = []
        file_stats = []
        
        print("=" * 100)
        print(f"FOUND {len(csv_files)} PREDICTION FILE(S)")
        print("=" * 100)
        for f in csv_files:
            print(f"  • {f}")
        
        for csv_file in csv_files:
            try:
                df, dataset_name, stats = process_csv(csv_file)
                file_stats.append({
                    'dataset': dataset_name,
                    'file': csv_file,
                    **stats,
                })
                all_data.append(df)
                print_dataset_analysis(csv_file, df, dataset_name, stats)
            except Exception as e:
                print(f"\n⚠ Error reading {csv_file}: {e}")
        
        if len(csv_files) > 1:
            print(f"\n{'=' * 100}")
            print("SUMMARY COMPARISON ACROSS ALL DATASETS (Overall)")
            print("=" * 100)
            
            summary_df = pd.DataFrame(file_stats)
            print(f"\n{'Dataset':<25} {'Samples':>12} {'Avg Error':>12} {'Median':>12} {'Std Dev':>12}")
            print("-" * 100)
            for _, row in summary_df.iterrows():
                print(f"{row['dataset']:<25} {row['samples']:>12,} {row['avg']:>11.2f}% {row['median']:>11.2f}% {row['std']:>11.2f}%")
            
            print(f"\n{'=' * 100}")
            print("COMBINED STATISTICS (ALL DATASETS)")
            print("=" * 100)
            
            combined_df = pd.concat(all_data, ignore_index=True)
            total_samples = len(combined_df)
            avg_all = combined_df['pct_error'].mean()
            median_all = combined_df['pct_error'].median()
            std_all = combined_df['pct_error'].std()
            min_all = combined_df['pct_error'].min()
            max_all = combined_df['pct_error'].max()
            
            print(f"\nOverall:")
            print(f"  Total samples: {total_samples:,}")
            print(f"  Average Percentage Error: {avg_all:.2f}%")
            print(f"  Median Percentage Error: {median_all:.2f}%")
            print(f"  Std Dev: {std_all:.2f}%")
            print(f"  Min: {min_all:.2f}%")
            print(f"  Max: {max_all:.2f}%")
        
        print("\n✅ Analysis complete!")
    
    # Otherwise, show interactive menu
    else:
        interactive_menu(csv_files)

if __name__ == "__main__":
    main()
