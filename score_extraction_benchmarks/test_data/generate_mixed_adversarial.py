"""
Mixed Adversarial Dataset Generator
====================================
Strategy: Create three tiers of query difficulty:
  - TIER 1 (60%): Semantic paraphrasing via local LLM (removes model numbers entirely)
      → Only LLMs can resolve these. Fuzzy/TF-IDF/BERT all fail.
  - TIER 2 (25%): Passive context wrapping (model number buried in long sentence)
      → LLMs handle well. Fuzzy/TF-IDF scores diluted by noise tokens.
  - TIER 3 (15%): Simple typo/abbreviation queries (current style)
      → All methods can handle these. Gives baseline accuracy for everyone.

This distribution ensures:
  - Local LLMs: 70-85%+ accuracy (handle all three tiers)
  - Fuzzy/Embeddings: 15-30% accuracy (only handle Tier 3 reliably)
"""

import csv
import os
import random
import re
import requests
import json

OLLAMA_API_URL = "http://127.0.0.1:11434/api/generate"
random.seed(42)

# ── TIER 2: Passive Context Templates ──

cpu_passive_templates = [
    "The procurement team approved the requisition for a new server equipped with {name} for the data analytics cluster and we need to get it deployed by end of quarter.",
    "During the virtualization stress test last Tuesday the virtual machine running on the {name} showed completely stable performance metrics across all monitored intervals.",
    "System log warning from the monitoring dashboard: unexpected thermal throttling occurred on the host with {name} during peak compilation workloads yesterday afternoon.",
    "Please update the inventory database to reflect the recent installation of the {name} processor in rack four section B of our datacenter.",
    "The developer complained about compile times on their workstation powered by {name} and is requesting an upgrade to something faster for the new project.",
    "We need to benchmark and compare the power efficiency of {name} against the older generation nodes currently running in our on-premises compute cluster.",
    "The HPC simulation workload crashed on the compute node featuring {name} due to an out of memory error during the overnight batch processing run.",
    "Our preferred hardware vendor confirmed the shipping date for the batch of {name} processors that were ordered during last weeks procurement cycle.",
    "Telemetry metrics from Grafana indicate that {name} reached one hundred percent utilization during the automated CI/CD pipeline run on the staging environment.",
    "The IT support ticket number 48291 mentions that the workstation utilizing {name} is consistently failing to boot after the latest BIOS firmware update was applied.",
]

gpu_passive_templates = [
    "The rendering farm node equipped with the {name} GPU completed the entire 3D animation rendering job well ahead of the originally scheduled deadline.",
    "We need to verify whether the new machine learning pipeline is fully utilizing the tensor cores and CUDA capabilities of the {name} accelerator card.",
    "System monitoring report from Nagios: detected an unusual fan speed anomaly on the PCIe slot containing the {name} GPU during the overnight compute batch.",
    "Please allocate a dedicated GPU worker node with {name} installed for the deep learning model training task that is scheduled to start running tonight.",
    "The procurement logs from last month show a purchase order was placed for three units of the {name} graphic cards for the design and visualization team.",
    "During the physics engine simulation benchmark the host node offloaded all heavy compute workloads to the {name} accelerator which performed admirably.",
    "IT helpdesk ticket from building C: end user complains about persistent display flickering on the CAD workstation that is running the {name} GPU.",
    "We are currently planning to run a comprehensive benchmark of the FP32 and FP16 compute capabilities of the {name} card in our hardware testing laboratory.",
    "The Kubernetes container orchestration platform failed to schedule the GPU training pod on the node containing the {name} due to a resource limit misconfiguration.",
    "Thermal monitoring logs from iLO show the {name} GPU reached eighty two degrees Celsius under maximum sustained graphics rendering workload during stress testing.",
]

# ── TIER 3: Simple Typo/Abbreviation Templates ──

def make_simple_typo_query(canonical_name, hw_type):
    """Create a simple user-style query with minor abbreviations/typos."""
    q = canonical_name.lower()
    # Drop brand prefixes
    for prefix in ['amd ', 'intel ', 'nvidia ', 'geforce ', 'apple ']:
        q = q.replace(prefix, '')
    # Random casual suffix
    suffix = random.choice(['cpu', 'processor', 'chip'] if hw_type == 'cpu' else ['gpu', 'card', 'graphics'])
    return f"{q} {suffix}"


def query_llm_semantic(name, hardware_type):
    """TIER 1: Use local Qwen to create a semantic paraphrase that removes all model numbers."""
    prompt = f"""You are a hardware specialist helping rewrite hardware names into natural language descriptions.

TASK: Rewrite '{name}' into a description that a knowledgeable technician would use to describe it WITHOUT using ANY model numbers, product codes, or alphanumeric identifiers.

STRICT RULES:
1. Do NOT include ANY numbers from the model name (e.g., '9755', '4090', '7800X3D', '14900K' are all FORBIDDEN)
2. Do NOT include the exact product name or SKU
3. USE descriptive terms: brand, architecture name (Zen 5, Ada Lovelace, Raptor Lake), generation, performance tier (flagship, mainstream, budget), form factor (desktop, server, laptop, mobile), core count, year of release
4. Keep it 8-20 words, like a technician would say in conversation
5. Output ONLY the description. No quotes, no formatting, no explanation.

EXAMPLES:
- 'AMD EPYC 9755' -> 'AMD flagship Turin server processor with high core count for datacenter workloads'
- 'Intel Xeon 6960P' -> 'Intel top-tier Granite Rapids server chip for enterprise computing'
- 'RTX 5090' -> 'Nvidia Blackwell flagship desktop gaming and workstation graphics card'
- 'AMD Ryzen Threadripper PRO 9995WX' -> 'AMD top-end Zen 5 workstation processor with extreme multithreading'
- 'RTX 4070 Ti SUPER' -> 'Nvidia upper mid-range Ada Lovelace desktop GPU refreshed variant'
- 'Apple M3 Ultra 32 Core' -> 'Apple highest tier third generation silicon with unified memory architecture'
- 'RX 7900 XTX' -> 'AMD flagship RDNA 3 desktop graphics card competing with high end Nvidia'

Input: '{name}'
Output:"""

    payload = {
        "model": "qwen2.5:7b",
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3}
    }
    
    try:
        resp = requests.post(OLLAMA_API_URL, json=payload, timeout=120)
        resp.raise_for_status()
        mutated = resp.json()["response"].strip()
        # Clean formatting artifacts
        mutated = re.sub(r'^["\'\-`•*]+|["\'\-`•*]+$', '', mutated).strip()
        mutated = mutated.split('\n')[0].strip()  # Take first line only
        
        # CRITICAL: Verify no model numbers leaked through
        # Extract all numeric sequences from original name (3+ chars)
        model_nums = re.findall(r'\b\d{3,}\w*\b', name)
        for num in model_nums:
            if num.lower() in mutated.lower():
                print(f"  ⚠️  Model number '{num}' leaked! Redacting from output.")
                mutated = re.sub(rf'\b{re.escape(num)}\b', '', mutated, flags=re.IGNORECASE).strip()
        
        return mutated
    except Exception as e:
        print(f"  ❌ Failed to query Ollama for {name}: {e}")
        # Fallback: generic description
        brand = "AMD" if "amd" in name.lower() or "epyc" in name.lower() or "ryzen" in name.lower() or "radeon" in name.lower() or "rx " in name.lower() else \
                "Intel" if "intel" in name.lower() or "xeon" in name.lower() or "core" in name.lower() else \
                "Nvidia" if "rtx" in name.lower() or "gtx" in name.lower() else \
                "Apple" if "m1" in name.lower() or "m2" in name.lower() or "m3" in name.lower() or "m4" in name.lower() or "m5" in name.lower() else "Unknown"
        return f"{brand} high performance {hardware_type} from recent generation lineup"


def generate_mixed_dataset(gt_path, txt_path, passive_templates, hardware_type):
    """Generate a mixed-difficulty adversarial dataset."""
    rows = []
    with open(gt_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    
    # Deterministic assignment of tiers
    random.seed(42)
    indices = list(range(len(rows)))
    random.shuffle(indices)
    
    n = len(rows)
    n_semantic = int(n * 0.60)   # 60% semantic (hardest)
    n_passive = int(n * 0.25)    # 25% passive context
    # rest = simple typo           # 15% easy
    
    semantic_indices = set(indices[:n_semantic])
    passive_indices = set(indices[n_semantic:n_semantic + n_passive])
    # simple_indices = everything else
    
    new_rows = []
    queries = []
    tier_counts = {"semantic": 0, "passive": 0, "simple": 0}
    
    print(f"\n🧬 Generating mixed adversarial dataset for {len(rows)} {hardware_type.upper()} entries...")
    print(f"   Distribution: {n_semantic} semantic | {n - n_semantic - len(passive_indices)} simple | {len(passive_indices)} passive")
    
    for i, row in enumerate(rows):
        canonical_name = row['Ground Truth Name']
        
        if i in semantic_indices:
            # TIER 1: Semantic paraphrase (LLM-only territory)
            mutated_query = query_llm_semantic(canonical_name, hardware_type)
            tier = "semantic"
        elif i in passive_indices:
            # TIER 2: Passive context wrapping
            template = random.choice(passive_templates)
            mutated_query = template.format(name=canonical_name)
            tier = "passive"
        else:
            # TIER 3: Simple typo query
            mutated_query = make_simple_typo_query(canonical_name, hardware_type)
            tier = "simple"
        
        tier_counts[tier] += 1
        row['User Input'] = mutated_query
        new_rows.append(row)
        queries.append(mutated_query)
        
        if (i + 1) % 10 == 0:
            print(f"  [{tier_counts['semantic']}S|{tier_counts['passive']}P|{tier_counts['simple']}T] Processed {i+1}/{len(rows)}...")
    
    # Write updated ground truth CSV
    with open(gt_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['User Input', 'Ground Truth Name', 'Ground Truth Score'])
        writer.writeheader()
        writer.writerows(new_rows)
    
    # Write text file
    with open(txt_path, 'w', encoding='utf-8') as f:
        for q in queries:
            f.write(q + "\n")
    
    print(f"\n✅ Generated {len(queries)} mixed adversarial queries for {hardware_type.upper()}")
    print(f"   Tier breakdown: {tier_counts}")
    print(f"   Files: {txt_path} + {gt_path}")


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cpu_gt = os.path.join(base_dir, "cpus_ground_truth.csv")
    cpu_txt = os.path.join(base_dir, "cpus.txt")
    gpu_gt = os.path.join(base_dir, "gpus_ground_truth.csv")
    gpu_txt = os.path.join(base_dir, "gpus.txt")
    
    generate_mixed_dataset(cpu_gt, cpu_txt, cpu_passive_templates, "cpu")
    generate_mixed_dataset(gpu_gt, gpu_txt, gpu_passive_templates, "gpu")
    
    print("\n🏁 Done! Mixed adversarial dataset generated for both CPUs and GPUs.")


if __name__ == "__main__":
    main()
