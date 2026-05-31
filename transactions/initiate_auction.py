#!/usr/bin/env python3
import requests
import sys
import argparse
import random
import os

def get_workloads():
    cpu_dir = "benchmarks_extractors/cpu"
    gpu_dir = "benchmarks_extractors/gpu"
    
    cpu_workloads = []
    if os.path.exists(cpu_dir):
        cpu_workloads = [f for f in os.listdir(cpu_dir) if f.endswith(".py")]
    
    gpu_workloads = []
    if os.path.exists(gpu_dir):
        gpu_workloads = [f for f in os.listdir(gpu_dir) if f.endswith(".py")]
        
    return cpu_workloads, gpu_workloads

def main():
    cpu_ws, gpu_ws = get_workloads()
    
    parser = argparse.ArgumentParser(description="Initiate an ECEDiTS auction via terminal.")
    parser.add_argument("--id", help="Workload ID (default: random)", default=None)
    parser.add_argument("--type", choices=["cpu", "gpu"], default=None, help="Workload type")
    parser.add_argument("--workload", help="Specific workload filename")
    parser.add_argument("--model", default="Intel Xeon Gold", help="Target CPU/GPU model reference")
    parser.add_argument("--time", default="300", help="Estimated execution time")
    parser.add_argument("--memory", default="1024", help="Estimated memory (MB)")
    parser.add_argument("--ip", default="10.0.0.5", help="Client IP address")
    parser.add_argument("--url", default="http://localhost:4000/api/start-auction", help="API Gate URL")

    args = parser.parse_args()

    workload_type = args.type
    workload_name = args.workload

    if not workload_name:
        print("\n--- Available Workloads ---")
        all_workloads = []
        for w in cpu_ws:
            all_workloads.append(("cpu", w))
        for w in gpu_ws:
            all_workloads.append(("gpu", w))
            
        for i, (t, w) in enumerate(all_workloads):
            print(f"{i+1}. [{t.upper()}] {w}")
            
        try:
            choice = int(input(f"\nSelect a workload (1-{len(all_workloads)}): "))
            selected_type, selected_workload = all_workloads[choice-1]
            workload_type = selected_type
            workload_name = selected_workload
        except (ValueError, IndexError):
            print("❌ Invalid choice. Exiting.")
            sys.exit(1)
    
    if not workload_type:
        workload_type = "cpu" if workload_name in cpu_ws else "gpu"

    workload_id = args.id or f"real-{workload_name.split('.')[0]}-{random.randint(100, 999)}"
    
    print(f"\n🚀 Initiating {workload_type.upper()} auction for {workload_id}...")
    print(f"📦 Workload: {workload_name}")
    print(f"⏱️  Predicted Time: {args.time}s")
    print(f"💾 Predicted Memory: {args.memory}MB")
    
    params = {
        "workload_id": workload_id,
        "cpu_name": args.model,
        "time": args.time,
        "memory": args.memory,
        "ip": args.ip,
        "workload_type": workload_type,
        "workload_name": workload_name
    }

    try:
        response = requests.get(args.url, params=params)
        response.raise_for_status()
        print(f"✅ Success: {response.json().get('message', 'Auction started')}")
    except Exception as e:
        print(f"❌ Error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Details: {e.response.text}")
        sys.exit(1)

if __name__ == "__main__":
    main()
