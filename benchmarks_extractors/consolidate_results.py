import os
import csv
import glob

def consolidate():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    raw_dir = os.path.join(base_dir, "results", "raw")
    output_file = os.path.join(base_dir, "results", "all_benchmarks.csv")
    +
    if not os.path.exists(raw_dir):
        print(f"No raw results found in {raw_dir}")
        return

    csv_files = glob.glob(os.path.join(raw_dir, "**", "*.csv"), recursive=True)
    if not csv_files:
        print("No CSV files to consolidate.")
        return

    print(f"Found {len(csv_files)} individual benchmark runs. Consolidating...")

    all_data = []
    header = None

    for file_path in csv_files:
        try:
            with open(file_path, 'r', newline='') as f:
                reader = csv.reader(f)
                file_header = next(reader)
                if header is None:
                    header = file_header
                
                for row in reader:
                    all_data.append(row)
        except Exception as e:
            print(f"Error reading {file_path}: {e}")

    if not all_data:
        print("No data found in CSV files.")
        return

    # Write consolidated file
    with open(output_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(all_data)

    print(f"✅ Successfully consolidated into: {output_file}")
    print(f"Total records: {len(all_data)}")

if __name__ == "__main__":
    consolidate()
