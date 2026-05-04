#!/usr/bin/env python3
import requests
import sys
import argparse
import random

def main():
    parser = argparse.ArgumentParser(description="Initiate an ECEDiTS auction via terminal.")
    parser.add_argument("--id", help="Workload ID (default: random)", default=None)
    parser.add_argument("--type", choices=["cpu", "gpu"], default="cpu", help="Workload type")
    parser.add_argument("--model", default="Intel Xeon Gold", help="Target CPU/GPU model reference")
    parser.add_argument("--time", default="300", help="Estimated execution time")
    parser.add_argument("--ip", default="10.0.0.5", help="Client IP address")
    parser.add_argument("--url", default="http://localhost:4000/api/start-auction", help="API Gate URL")

    args = parser.parse_args()

    workload_id = args.id or f"term-{random.randint(1000, 9999)}"
    
    print(f"🚀 Initiating {args.type.upper()} auction for {workload_id}...")
    
    params = {
        "workload_id": workload_id,
        "cpu_name": args.model,
        "time": args.time,
        "ip": args.ip,
        "workload_type": args.type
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
