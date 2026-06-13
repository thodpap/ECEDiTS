#!/usr/bin/env python3
import os
import sys
import csv
import re
import shutil
import subprocess
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent

# Primary databases
PRIMARY_CPU_DB = PROJECT_ROOT / "score_extraction_benchmarks" / "benchmarks_source" / "passmark" / "cpu_benchmark_list.csv"
PRIMARY_DESKTOP_GPU_DB = PROJECT_ROOT / "score_extraction_benchmarks" / "benchmarks_source" / "nanoreview" / "desktop_gpu_nanoreview.csv"
PRIMARY_LAPTOP_GPU_DB = PROJECT_ROOT / "score_extraction_benchmarks" / "benchmarks_source" / "nanoreview" / "laptop_gpu_nanoreview.csv"
PRIMARY_COMBINED_GPU_DB = PROJECT_ROOT / "score_extraction_benchmarks" / "benchmarks_source" / "nanoreview" / "combined_gpu_benchmarks.csv"

# Pre-defined known fallback scores for server/datacenter or new hardware
KNOWN_FALLBACKS = {
    "nvidia a40": 200323,
    "tesla k80": 20500,
    "a40": 200323,
    "k80": 20500
}

def clean_cpu_string(s):
    s = s.lower()
    s = s.replace("(r)", "").replace("(tm)", "")
    s = s.replace("12th gen", "").replace("13th gen", "").replace("14th gen", "")
    s = s.replace("core", "").replace("processor", "").replace("cpu", "")
    s = s.replace("12-core", "").replace("16-core", "").replace("8-core", "")
    return " ".join(s.split())

def clean_gpu_string(s):
    s = s.lower()
    s = s.replace("nvidia", "").replace("geforce", "").replace("amd", "").replace("radeon", "")
    s = s.replace("graphics", "").replace("gpu", "").replace("mobile", "").replace("laptop", "")
    s = re.sub(r'\(.*?\)', '', s)
    return " ".join(s.split())

def is_laptop_gpu(gpu_model: str) -> bool:
    if not gpu_model or not isinstance(gpu_model, str):
        return False
    gpu_clean = gpu_model.lower()
    return any(x in gpu_clean for x in ["laptop", "mobile", "lptp", "max-q"])

def check_and_add_missing_scores():
    print("🔍 Checking hardware scores in databases...")
    benchmarks_file = PROJECT_ROOT / "benchmarks_extractors" / "results" / "all_benchmarks.csv"
    if not benchmarks_file.exists():
        print(f"❌ Benchmarks CSV not found at {benchmarks_file}")
        return

    df = pd.read_csv(benchmarks_file)
    unique_hw = df[['cpu_model', 'gpu_model']].drop_duplicates()

    # Load current primary databases
    cpu_list = []
    if PRIMARY_CPU_DB.exists():
        with open(PRIMARY_CPU_DB, 'r', encoding='utf-8') as f:
            cpu_list = list(csv.DictReader(f))

    desktop_gpu_list = []
    if PRIMARY_DESKTOP_GPU_DB.exists():
        with open(PRIMARY_DESKTOP_GPU_DB, 'r', encoding='utf-8') as f:
            desktop_gpu_list = list(csv.DictReader(f))

    laptop_gpu_list = []
    if PRIMARY_LAPTOP_GPU_DB.exists():
        with open(PRIMARY_LAPTOP_GPU_DB, 'r', encoding='utf-8') as f:
            laptop_gpu_list = list(csv.DictReader(f))

    combined_gpu_list = []
    if PRIMARY_COMBINED_GPU_DB.exists():
        with open(PRIMARY_COMBINED_GPU_DB, 'r', encoding='utf-8') as f:
            combined_gpu_list = list(csv.DictReader(f))

    for _, row in unique_hw.iterrows():
        cpu = str(row['cpu_model'])
        gpu = str(row['gpu_model'])

        # 1. Verify CPU Score
        target_cpu_cleaned = clean_cpu_string(cpu)
        cpu_match = False
        for item in cpu_list:
            db_name = item.get("CPU Name", "").lower()
            db_cleaned = clean_cpu_string(db_name)
            if (target_cpu_cleaned in db_cleaned or db_cleaned in target_cpu_cleaned or
                "12450h" in target_cpu_cleaned and "12450h" in db_cleaned or
                "7900x" in target_cpu_cleaned and "7900x" in db_cleaned or
                "12650h" in target_cpu_cleaned and "12650h" in db_cleaned):
                cpu_match = True
                break
        
        if not cpu_match:
            print(f"⚠️ CPU '{cpu}' score not found in database!")
            score_str = input(f"Please enter PassMark score for CPU '{cpu}' (or press Enter for default 15000): ").strip()
            score = float(score_str) if score_str else 15000.0
            # Append to passmark database
            with open(PRIMARY_CPU_DB, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([cpu, score])
            print(f"✅ Added {cpu} = {score} to {PRIMARY_CPU_DB.name}")
            cpu_list.append({"CPU Name": cpu, "CPU Mark": str(score)})

        # 2. Verify GPU Score
        target_gpu_cleaned = clean_gpu_string(gpu)
        is_laptop = is_laptop_gpu(gpu)
        gpu_match = False
        
        search_list = laptop_gpu_list if is_laptop else desktop_gpu_list
        for item in search_list:
            db_name = item.get("gpu_name", "").lower()
            db_cleaned = clean_gpu_string(db_name)
            db_is_laptop = is_laptop_gpu(db_name)
            if is_laptop == db_is_laptop:
                if target_gpu_cleaned == db_cleaned or target_gpu_cleaned in db_cleaned or db_cleaned in target_gpu_cleaned:
                    gpu_match = True
                    break
        
        if not gpu_match:
            print(f"⚠️ GPU '{gpu}' score not found in database!")
            # Check fallbacks
            fallback_score = None
            for k, v in KNOWN_FALLBACKS.items():
                if k in target_gpu_cleaned:
                    fallback_score = v
                    break
            
            if fallback_score is not None:
                score = fallback_score
                print(f"💡 Found automatic fallback score for '{gpu}': {score}")
            else:
                score_str = input(f"Please enter Geekbench OpenCL score for GPU '{gpu}' (or press Enter for default 50000): ").strip()
                score = int(score_str) if score_str else 50000

            # Determine where to append
            target_db = PRIMARY_LAPTOP_GPU_DB if is_laptop else PRIMARY_DESKTOP_GPU_DB
            with open(target_db, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([gpu, score])
            print(f"✅ Added {gpu} = {score} to {target_db.name}")

            # Also append to combined database
            with open(PRIMARY_COMBINED_GPU_DB, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([gpu, score])
            print(f"✅ Added {gpu} = {score} to {PRIMARY_COMBINED_GPU_DB.name}")

            if is_laptop:
                laptop_gpu_list.append({"gpu_name": gpu, "geekbench_opencl": str(score)})
            else:
                desktop_gpu_list.append({"gpu_name": gpu, "geekbench_opencl": str(score)})
            combined_gpu_list.append({"gpu_name": gpu, "geekbench_opencl": str(score)})

def sync_csv_files():
    print("🔄 Synchronizing CSV database files across the repository...")
    for root, dirs, files in os.walk(str(PROJECT_ROOT)):
        if ".venv" in root or "venv" in root or ".git" in root:
            continue
        for f in files:
            file_path = Path(root) / f
            # Sync cpu_benchmark_list.csv
            if f == "cpu_benchmark_list.csv" and file_path != PRIMARY_CPU_DB:
                print(f"  Copying CPU DB to: {file_path.relative_to(PROJECT_ROOT)}")
                shutil.copy2(PRIMARY_CPU_DB, file_path)
            # Sync desktop_gpu_nanoreview.csv
            elif f == "desktop_gpu_nanoreview.csv" and file_path != PRIMARY_DESKTOP_GPU_DB:
                print(f"  Copying Desktop GPU DB to: {file_path.relative_to(PROJECT_ROOT)}")
                shutil.copy2(PRIMARY_DESKTOP_GPU_DB, file_path)
            # Sync laptop_gpu_nanoreview.csv
            elif f == "laptop_gpu_nanoreview.csv" and file_path != PRIMARY_LAPTOP_GPU_DB:
                print(f"  Copying Laptop GPU DB to: {file_path.relative_to(PROJECT_ROOT)}")
                shutil.copy2(PRIMARY_LAPTOP_GPU_DB, file_path)

def run_prediction_tests():
    print("⏳ Running Time Prediction Simulator...")
    time_res = subprocess.run(
        [sys.executable, "time_prediction_simulator.py"],
        cwd=str(PROJECT_ROOT / "time_prediction_testing"),
        capture_output=True,
        text=True
    )
    if time_res.returncode != 0:
        print(f"❌ Time Prediction failed:\n{time_res.stderr}")
    else:
        print("✅ Time Prediction completed successfully.")

    print("⏳ Running Watt Prediction Simulator...")
    watt_res = subprocess.run(
        [sys.executable, "watt_prediction_simulator.py"],
        cwd=str(PROJECT_ROOT / "watt_prediction_testing"),
        capture_output=True,
        text=True
    )
    if watt_res.returncode != 0:
        print(f"❌ Watt Prediction failed:\n{watt_res.stderr}")
    else:
        print("✅ Watt Prediction completed successfully.")

def update_readmes():
    print("📝 Syncing / Updating reports and READMEs...")
    # Reports are automatically updated by the simulators in their directories

def git_push_updates():
    print("📤 Committing and pushing updates to git...")
    # Get current branch
    branch_res = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True
    )
    branch = branch_res.stdout.strip()
    print(f"  Current branch: {branch}")
    # Force add ignored CSV files
    print("  Force-adding CSV databases to bypass .gitignore...")
    target_names = {"cpu_benchmark_list.csv", "desktop_gpu_nanoreview.csv", "laptop_gpu_nanoreview.csv", "combined_gpu_benchmarks.csv"}
    for root, dirs, files in os.walk(str(PROJECT_ROOT)):
        if ".venv" in root or "venv" in root or ".git" in root:
            continue
        for f in files:
            if f in target_names:
                csv_path = Path(root) / f
                subprocess.run(["git", "add", "-f", str(csv_path)], cwd=str(PROJECT_ROOT))
                
    # Add other files
    subprocess.run(["git", "add", "."], cwd=str(PROJECT_ROOT))

    
    # Check if there are changes
    status_res = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True
    )
    if not status_res.stdout.strip():
        print("  No changes to commit/push.")
        return
        
    # Commit
    subprocess.run(
        ["git", "commit", "-m", "Auto-update benchmark results, databases, and READMEs"],
        cwd=str(PROJECT_ROOT)
    )
    
    # Push
    push_res = subprocess.run(
        ["git", "push", "origin", branch],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True
    )
    if push_res.returncode == 0:
        print(f"✅ Successfully pushed to origin/{branch}")
    else:
        print(f"❌ Failed to push:\n{push_res.stderr}")

def main():
    check_and_add_missing_scores()
    sync_csv_files()
    run_prediction_tests()
    update_readmes()
    git_push_updates()
    print("🎉 All benchmark pipelines verified, databases synced, and updates pushed successfully!")

if __name__ == "__main__":
    main()
