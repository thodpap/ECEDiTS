"""Multi-mode auction experiment harness.

Reads test/fixtures/worker/bids_fixture.json (50 pre-computed bids), runs four
sequential auctions through the live FastAPI orchestrator under modes
{price, co2, hybrid, time}, and writes experiment_results.json next to this file.

Before every auction the orchestrator's waiting-time registry is reset and
re-seeded with the SAME warm state: BUSY_FRACTION of the fleet is already
executing a workload at a random completion percentage (5–95%), so waiting
times are non-trivial and the client's MAX_WAITING_TIME_S constraint actually
rules nodes out. Identical seeding per mode keeps the modes comparable.

Prereqs (each in its own terminal):
  1) bash api/start_mongo.sh
  2) python api/server.py     # starts gRPC orchestrator on :50051
  3) python api/api.py        # starts FastAPI shim on :3000
Then:
  python api/run_experiment.py
"""
import json
import random
import threading
import time
from pathlib import Path

import requests

HERE     = Path(__file__).resolve().parent
FIXTURE  = HERE.parent / "test/fixtures/worker/bids_fixture.json"
RESULTS  = HERE / "experiment_results.json"
API      = "http://localhost:3000"
MODES    = ["price", "co2", "hybrid", "time"]
ORCH_IP  = "10.0.0.0"
AUCTION_SETTLE_PAD_S = 5  # safety margin between auctions

# Warm-state seeding: fraction of nodes already executing a workload when the
# auction opens, and the client's tolerance for waiting. The busy workload's
# total duration is the node's own fixture execution time.
BUSY_FRACTION      = 0.3
BUSY_PCT_RANGE     = (5.0, 95.0)   # completion % of the in-flight workload
BUSY_SEED          = 42            # same warm state for every mode
MAX_WAITING_TIME_S = 300.0         # client constraint; 0 disables


def seed_busy_nodes(fixture):
    """Reset the orchestrator registry and mark BUSY_FRACTION of nodes busy.

    Uses a fixed RNG seed so every mode starts from the identical warm state.
    Returns the seeded state for the results JSON.
    """
    rng = random.Random(BUSY_SEED)
    reset = requests.get(f"{API}/resetSchedule", timeout=30)
    print(f"  /resetSchedule → {reset.text}")

    seeded = []
    for ip, bid in fixture["bids"].items():
        if rng.random() >= BUSY_FRACTION:
            continue
        pct = rng.uniform(*BUSY_PCT_RANGE)
        total = float(bid["execution_time_s"])
        r = requests.get(f"{API}/seedBusy/{ip}", params={
            "workload_id":      f"warmup_{ip}",
            "total_duration_s": total,
            "completion_pct":   pct,
        }, timeout=30)
        seeded.append({
            "ip": ip,
            "completion_pct": pct,
            "total_duration_s": total,
            "remaining_s": total * (1.0 - pct / 100.0),
        })
    print(f"  seeded {len(seeded)}/{len(fixture['bids'])} nodes busy "
          f"(remaining {min((s['remaining_s'] for s in seeded), default=0):.0f}–"
          f"{max((s['remaining_s'] for s in seeded), default=0):.0f}s)")
    return seeded


def submit_for_node(workload_id, ip, bid, sink, lock):
    params = {
        "ip": ip,
        "cpu_model":     bid["cpu"],
        "location":      bid["location"],
        "total_price":   bid["total_price"],
        "kW_execution":  bid["predicted_power_kW"],
        "execution_time": bid["execution_time_s"],
        "total_co2_g":              bid["total_co2_g"],
        "operational_co2_g":        bid["operational_co2_g"],
        "embodied_co2_g":           bid["embodied_co2_g"],
        "pue":                      bid["pue"],
        "grid_intensity_gco2_per_kwh": bid["grid_intensity_gco2_per_kwh"],
        "it_energy_kwh":            bid["it_energy_kwh"],
        "facility_energy_kwh":      bid["facility_energy_kwh"],
        "electricity_price_per_kwh": bid["electricity_price_per_kwh"],
        "embodied_kg_total":        bid["embodied_kg_total"],
    }
    try:
        r = requests.get(f"{API}/submitBids/{workload_id}", params=params, timeout=300)
        result = r.json()
    except Exception as e:
        result = {"error": str(e), "ip": ip}
    with lock:
        sink[ip] = result


def run_one_mode(base_id, mode, fixture):
    workload_id = f"{base_id}_{mode}"
    print(f"\n=== Starting auction {workload_id} (mode={mode}) ===")

    # Identical warm state for every mode: reset + reseed the busy registry.
    seeded_busy = seed_busy_nodes(fixture)

    start_resp = requests.get(f"{API}/startAuction/{workload_id}", params={
        "cpu_name":         fixture["client_cpu"],
        "time":             fixture["client_time"],
        "ip":               ORCH_IP,
        "auction_mode":     mode,
        "max_waiting_time": MAX_WAITING_TIME_S,
    }, timeout=30)
    print(f"  /startAuction → {start_resp.text}")
    time.sleep(2)  # let the servicer flip auction_active=True

    sink, lock, threads = {}, threading.Lock(), []
    t0 = time.time()
    for ip, bid in fixture["bids"].items():
        t = threading.Thread(target=submit_for_node, args=(workload_id, ip, bid, sink, lock))
        threads.append(t)
        t.start()
    for t in threads:
        t.join()
    print(f"  all {len(threads)} bid threads joined after {time.time()-t0:.1f}s")

    history = requests.get(f"{API}/history/{workload_id}", timeout=30).json()
    print(f"  winner={history.get('winner')} bid_price={history.get('final_price')} "
          f"wait={history.get('winner_waiting_time')}s exec={history.get('winner_expected_time')}s")
    return {"seeded_busy": seeded_busy, "per_bidder": sink, "history": history}


def main():
    fixture = json.loads(FIXTURE.read_text())
    base = f"exp-{int(time.time())}"
    print(f"experiment base_id = {base}; {len(fixture['bids'])} bidders; modes={MODES}")
    print(f"warm state: busy_frac={BUSY_FRACTION} seed={BUSY_SEED} "
          f"max_waiting_time={MAX_WAITING_TIME_S}s")

    out = {
        "base_id": base,
        "client":  {"cpu": fixture["client_cpu"], "time": fixture["client_time"]},
        "config":  {
            "busy_fraction":      BUSY_FRACTION,
            "busy_pct_range":     list(BUSY_PCT_RANGE),
            "busy_seed":          BUSY_SEED,
            "max_waiting_time_s": MAX_WAITING_TIME_S,
        },
        "modes":   {},
    }
    for mode in MODES:
        out["modes"][mode] = run_one_mode(base, mode, fixture)
        time.sleep(AUCTION_SETTLE_PAD_S)

    RESULTS.write_text(json.dumps(out, indent=2, default=str) + "\n")
    print(f"\nWrote {RESULTS}")
    print("Winners:")
    for mode in MODES:
        h = out["modes"][mode]["history"]
        print(f"  {mode:<7} → {h.get('winner', '?'):<12} "
              f"final_price={h.get('final_price', '?'):<10} "
              f"winner_total_co2_g={h.get('winner_total_co2_g', '?'):<10} "
              f"wait={h.get('winner_waiting_time', '?')}s "
              f"exec={h.get('winner_expected_time', '?')}s")


if __name__ == "__main__":
    main()
