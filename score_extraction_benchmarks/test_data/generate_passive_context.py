import csv
import os
import random

cpu_templates = [
    "The procurement team approved the requisition for a new server equipped with {name} for the data analytics cluster.",
    "During the virtualization stress test, the virtual machine running on {name} showed stable performance metrics.",
    "System log warning: unexpected thermal throttling occurred on the host with {name} during peak compilation workloads.",
    "Please update the inventory database to reflect the installation of the {name} processor in rack 4 B.",
    "The developer complained about compile times on their workstation powered by {name}, requesting an upgrade.",
    "We need to compare the power efficiency of {name} against the older generation nodes in our local cluster.",
    "The simulation workload crashed on the compute node featuring {name} due to an out of memory error.",
    "Our hardware vendor confirmed the shipping date for the batch of {name} processors ordered last week.",
    "Telemetry metrics indicate that {name} reached 100 percent utilization during the automated pipeline run.",
    "The IT support ticket mentions that the workstation utilizing {name} is failing to boot after the BIOS update."
]

gpu_templates = [
    "The rendering node equipped with the {name} GPU completed the 3D animation job ahead of schedule.",
    "We need to verify if the machine learning pipeline is fully utilizing the tensor cores of {name}.",
    "System monitor report: detected an fan speed anomaly on the PCIe slot containing {name} GPU.",
    "Please allocate a GPU worker node with {name} for the deep learning training task starting tonight.",
    "The procurement logs show a purchase order for three units of the {name} graphic cards for the design team.",
    "During the game physics simulation, the host node offloaded the computations to the {name} accelerator.",
    "IT helpdesk ticket: user complains about display flicker on the workstation running {name} GPU.",
    "We are planning to benchmark the FP32 compute capability of the {name} card in our local testing lab.",
    "The container orchestration platform failed to schedule the GPU pod on the node containing {name}.",
    "Thermal logs show the {name} GPU reached 82 degrees Celsius under the maximum graphics workload."
]

def generate_passive_dataset(gt_path, txt_path, templates):
    rows = []
    # Read the ground truth file to get canonical names and scores
    with open(gt_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
            
    new_rows = []
    queries = []
    
    random.seed(42) # set seed for reproducibility
    
    for row in rows:
        canonical_name = row['Ground Truth Name']
        template = random.choice(templates)
        noisy_query = template.format(name=canonical_name)
        
        # Keep canonical name intact, wrap in conversational noise
        row['User Input'] = noisy_query
        new_rows.append(row)
        queries.append(noisy_query)
        
    # Write back the updated ground truth CSV
    with open(gt_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['User Input', 'Ground Truth Name', 'Ground Truth Score'])
        writer.writeheader()
        writer.writerows(new_rows)
        
    # Write back the text file list of queries
    with open(txt_path, 'w', encoding='utf-8') as f:
        for q in queries:
            f.write(q + "\n")
            
    print(f"Generated {len(queries)} noisy passive context queries in {txt_path} and synced ground truth at {gt_path}")

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cpu_gt = os.path.join(base_dir, "cpus_ground_truth.csv")
    cpu_txt = os.path.join(base_dir, "cpus.txt")
    gpu_gt = os.path.join(base_dir, "gpus_ground_truth.csv")
    gpu_txt = os.path.join(base_dir, "gpus.txt")
    
    generate_passive_dataset(cpu_gt, cpu_txt, cpu_templates)
    generate_passive_dataset(gpu_gt, gpu_txt, gpu_templates)

if __name__ == "__main__":
    main()
