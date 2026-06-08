"""
Mess Up Dataset - Apply realistic user typos to ground truth data.
Uses the proven messy_name() approach from the original committed version.
"""
import csv
import os
import random
import re

random.seed(42)

def messy_name(name):
    """Transform canonical hardware name into a realistic messy user query."""
    clean = name.lower()
    # Strip brand prefixes (users rarely type these)
    clean = clean.replace('intel core ', '').replace('intel ', '').replace('amd ', '')
    clean = clean.replace('nvidia ', '').replace('geforce ', '').replace('radeon ', '')
    clean = clean.replace(' @ ', ' ').replace('ghz', '').strip()
    
    # Common user representations:
    # 25% chance to remove spaces/dashes (e.g., epyc9755 or i9-14900k)
    r = random.random()
    if r < 0.125:
        clean = clean.replace(' ', '')
    elif r < 0.25:
        clean = clean.replace('-', '')
        
    # Standard lowercase abbreviation for mobile/laptop
    if 'laptop' in clean and random.random() < 0.5:
        clean = clean.replace('laptop', 'lptp')
    if 'mobile' in clean and random.random() < 0.5:
        clean = clean.replace('mobile', 'mob')

    return clean.strip()


def apply_messy_names(gt_path, txt_path):
    """Read ground truth CSV, mess up user input column, write back."""
    rows = []
    with open(gt_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    
    queries = []
    for row in rows:
        canonical = row['Ground Truth Name']
        messy = messy_name(canonical)
        row['User Input'] = messy
        queries.append(messy)
    
    # Write back CSV
    with open(gt_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['User Input', 'Ground Truth Name', 'Ground Truth Score'])
        writer.writeheader()
        writer.writerows(rows)
    
    # Write back txt
    with open(txt_path, 'w', encoding='utf-8') as f:
        for q in queries:
            f.write(q + "\n")
    
    print(f"✅ Messed up {len(queries)} entries in {os.path.basename(txt_path)}")
    print(f"   Samples: {queries[:8]}")


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    apply_messy_names(
        os.path.join(base_dir, "cpus_ground_truth.csv"),
        os.path.join(base_dir, "cpus.txt")
    )
    apply_messy_names(
        os.path.join(base_dir, "gpus_ground_truth.csv"),
        os.path.join(base_dir, "gpus.txt")
    )


if __name__ == "__main__":
    main()
