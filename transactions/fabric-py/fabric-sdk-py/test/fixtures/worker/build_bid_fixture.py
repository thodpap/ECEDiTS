"""One-time fixture builder for the 50-node, 3-auction experiment.

Reads nodes_50.json, calls find_price() for every (cpu, location) pair under a
fixed (client_cpu, client_time), and writes bids_fixture.json. OpenAI CPU-score
lookups are cached to cpu_scores_cache.json so re-runs are free and deterministic.

Commit nodes_50.json, cpu_scores_cache.json, and bids_fixture.json to the repo.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import find_price as fp

NODES_FILE   = HERE / "nodes_50.json"
SCORES_CACHE = HERE / "cpu_scores_cache.json"
BIDS_FIXTURE = HERE / "bids_fixture.json"

# Workload parameters — match what the orchestrator will announce in StartAuction
CLIENT_CPU  = "12th Gen Intel Core i7-12650H"
CLIENT_TIME = "1000"


def load_cache():
    if SCORES_CACHE.exists():
        return json.loads(SCORES_CACHE.read_text())
    return {}


def save_cache(cache):
    SCORES_CACHE.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n")


def install_cached_find_cpu_score():
    """Monkey-patch find_price.find_cpu_score to consult a disk cache first."""
    cache = load_cache()
    original = fp.find_cpu_score

    def cached(cpu):
        if cpu in cache:
            return int(cache[cpu])
        score = original(cpu)
        cache[cpu] = int(score)
        save_cache(cache)
        print(f"[cache miss → OpenAI] {cpu!r} → {score}")
        return int(score)

    fp.find_cpu_score = cached
    return cache


def main():
    nodes = json.loads(NODES_FILE.read_text())
    cache = install_cached_find_cpu_score()

    bids = {}
    for n in nodes:
        ip, cpu, loc = n["ip"], n["cpu"], n["location"]
        result = fp.find_price(cpu, CLIENT_CPU, CLIENT_TIME, loc)
        result["cpu"] = cpu
        result["location"] = loc
        bids[ip] = result
        print(f"  {ip:<12} cpu={cpu:<40} loc={loc:<12} "
              f"price=${result['total_price']:.5f}  co2={result['total_co2_g']:.3f}g")

    fixture = {
        "client_cpu":  CLIENT_CPU,
        "client_time": CLIENT_TIME,
        "bids": bids,
    }
    BIDS_FIXTURE.write_text(json.dumps(fixture, indent=2) + "\n")

    prices = [b["total_price"]  for b in bids.values()]
    co2s   = [b["total_co2_g"]  for b in bids.values()]
    print()
    print(f"Wrote {BIDS_FIXTURE.name}  ({len(bids)} bids)")
    print(f"  price range:   ${min(prices):.5f} … ${max(prices):.5f}")
    print(f"  co2 g range:    {min(co2s):.3f}    … {max(co2s):.3f}")
    print(f"  cpu_scores cached: {len(cache)}")


if __name__ == "__main__":
    main()
