import requests
import json
import os

GLOBAL_API = os.getenv("GLOBAL_API", "http://localhost:3000")

def check_global_health():
    print(f"Checking Global Orchestrator at {GLOBAL_API}...")
    try:
        resp = requests.get(f"{GLOBAL_API}/logs?limit=5", timeout=5)
        if resp.status_code == 200:
            print("✅ Global Orchestrator API is UP")
            return True
        else:
            print(f"❌ Global Orchestrator API returned status {resp.status_code}")
    except Exception as e:
        print(f"❌ Could not reach Global Orchestrator API: {e}")
    return False

def check_clusters():
    print("\nChecking Registered Clusters...")
    try:
        resp = requests.get(f"{GLOBAL_API}/clusters", timeout=5)
        clusters = resp.json()
        if not clusters:
            print("⚠️ No clusters registered.")
        for cluster in clusters:
            status = cluster.get('status', 'UNKNOWN')
            print(f"- {cluster['cluster_id']} ({cluster['cluster_type']}) at {cluster['orchestrator_ip']}:{cluster['port']} - Status: {status}")
            
            # Try to ping local orchestrator
            try:
                l_resp = requests.get(f"http://{cluster['orchestrator_ip']}:{cluster['port']}/", timeout=2)
                if l_resp.status_code == 200:
                    print(f"  ✅ Local Orchestrator is reachable")
                else:
                    print(f"  ❌ Local Orchestrator returned status {l_resp.status_code}")
            except:
                print(f"  ❌ Local Orchestrator is NOT reachable")
    except Exception as e:
        print(f"❌ Failed to fetch clusters: {e}")

if __name__ == "__main__":
    if check_global_health():
        check_clusters()
