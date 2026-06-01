import csv
import os
import pandas as pd

# Complete Query -> (Canonical Name) mapping
cpu_data = {
    "Core i9-14900K": "Intel Core i9-14900K",
    "ryzen 9 7950x": "AMD Ryzen 9 7950X",
    "13700k": "Intel Core i7-13700K",
    "ryzen 7 7800x3d": "AMD Ryzen 7 7800X3D",
    "12600k": "Intel Core i5-12600K",
    "ryzen 5 5600x": "AMD Ryzen 5 5600X",
    "apple m2 max": "Apple M2 Max 12 Core 3680 MHz",
    "12900k intel": "Intel Core i9-12900K",
    "AMD R9 5900X": "AMD Ryzen 9 5900X",
    "i7-12700k": "Intel Core i7-12700K",
    "5800x": "AMD Ryzen 7 5800X",
    "i5-11400": "Intel Core i5-11400 @ 2.60GHz",
    "ryzen 5 3600": "AMD Ryzen 5 3600",
    "i9 10900k": "Intel Core i9-10900K @ 3.70GHz",
    "3900x": "AMD Ryzen 9 3900X",
    "Intel 10700K": "Intel Core i7-10700K @ 3.80GHz",
    "AMD R7 3700X": "AMD Ryzen 7 3700X",
    "Core i5-10400F": "Intel Core i5-10400F @ 2.90GHz",
    "AMD R3 3100": "AMD Ryzen 3 3100",
    "i9-9900k": "Intel Core i9-9900K @ 3.60GHz",
    "AMD R7 2700X": "AMD Ryzen 7 2700X",
    "i7 9700k": "Intel Core i7-9700K @ 3.60GHz",
    "2600": "AMD Ryzen 5 2600",
    "9400f": "Intel Core i5-9400F @ 2.90GHz",
    "i7 8700k": "Intel Core i7-8700K @ 3.70GHz",
    "AMD R7 1700": "AMD Ryzen 7 1700",
    "Core i5-8400": "Intel Core i5-8400 @ 2.80GHz",
    "1600": "AMD Ryzen 5 1600",
    "7700k": "Intel Core i7-7700K @ 4.20GHz",
    "7500": "Intel Core i5-7500 @ 3.40GHz",
    "Intel 6700K": "Intel Core i7-6700K @ 4.00GHz",
    "6500": "Intel Core i5-6500 @ 3.20GHz",
    "4790k": "Intel Core i7-4790K @ 4.00GHz",
    "i5 4690k": "Intel Core i5-4690K @ 3.50GHz",
    "i7 4770k": "Intel Core i7-4770K @ 3.50GHz",
}

gpu_data = {
    "RTX 4090": "RTX 4090",
    "7900xtx": "RX 7900 XTX",
    "rtx 4080": "RTX 4080",
    "radeon rx 7900 xt": "RX 7900 XT",
    "rtx 4070 ti": "RTX 4070 Ti",
    "AMD RX 7800 XT": "RX 7800 XT",
    "3090 ti": "RTX 3090 Ti",
    "6950 xt": "RX 6950 XT",
    "3090": "RTX 3090",
    "rx 6900 xt": "RX 6900 XT",
    "rtx 3080 ti": "RTX 3080 Ti",
    "6800 xt": "RX 6800 XT",
    "rtx 3080": "RTX 3080",
    "AMD RX 6800": "RX 6800",
    "rtx 3070 ti": "RTX 3070 Ti",
    "rx 6750 xt": "RX 6750 XT",
    "3070": "RTX 3070",
    "rx 6700 xt": "RX 6700 XT",
    "RTX 3060Ti": "RTX 3060 Ti",
    "6650 xt": "RX 6650 XT",
    "Nvidia 3060": "RTX 3060",
    "AMD RX 6600 XT": "RX 6600 XT",
    "rtx 2080 ti": "RTX 2080 Ti",
    "5700 xt": "RX 5700 XT",
    "2080 super": "RTX 2080 SUPER",
}

def get_db():
    base_dir = "score_extraction_benchmarks"
    cpu_db = pd.read_csv(os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv"))
    
    gpu_d = pd.read_csv(os.path.join(base_dir, "benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv"))
    gpu_l = pd.read_csv(os.path.join(base_dir, "benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv"))
    gpu_db = pd.concat([gpu_d, gpu_l]).drop_duplicates(subset='gpu_name')
    return cpu_db, gpu_db

def write_gt(path, data_dict, db_df, name_col, score_col):
    with open(path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["User Input", "Ground Truth Name", "Ground Truth Score"])
        for q, name in data_dict.items():
            match = db_df[db_df[name_col] == name]
            score = match.iloc[0][score_col] if not match.empty else -1
            writer.writerow([q, name, score])

def write_sample(path, data_dict):
    with open(path, 'w') as f:
        for q in data_dict.keys():
            f.write(q + "\n")

if __name__ == "__main__":
    cpu_db, gpu_db = get_db()
    
    write_gt("score_extraction_benchmarks/test_data/cpus_ground_truth.csv", cpu_data, cpu_db, "CPU Name", "CPU Mark")
    write_gt("score_extraction_benchmarks/test_data/gpus_ground_truth.csv", gpu_data, gpu_db, "gpu_name", "geekbench_opencl")
    
    write_sample("score_extraction_benchmarks/test_data/cpus_sample.txt", cpu_data)
    write_sample("score_extraction_benchmarks/test_data/gpus_sample.txt", gpu_data)

    print("✅ Ground Truth and Samples updated with dynamic scores.")
