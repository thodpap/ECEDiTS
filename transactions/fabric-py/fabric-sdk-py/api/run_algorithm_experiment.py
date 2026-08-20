"""Winner-determination algorithm comparison experiment.

Goal
----
Prove that OUR cost-aware auction (resources1.determine_winner_auction) selects
better workload hosts than naive baselines — cheaper under mode=price/co2,
faster-to-completion under mode=time — the first baseline being round robin
(resources1.determine_winner_round_robin).

Why this is an *offline* harness
--------------------------------
The live stack (docker compose nodes -> gRPC orchestrator -> 90s auction timer)
can only settle one auction every ~90 seconds, so it cannot drive the large bid
sets / many rounds needed to make the difference statistically convincing.
Instead we feed bids straight into the single dispatcher,
`resources1.determine_winner(bids, method=...)`, exactly as the server would.

What it does
------------
1. Reads the real 50-bid fixture (test/fixtures/worker/bids_fixture.json) to get
   a realistic price / CO2 / execution-time distribution produced by find_price.
2. Scales it up to a MUCH larger fleet of N nodes (default 1000) by resampling
   those real nodes, so the auction input is "way larger" than production.
3. Simulates a timeline: one auction arrives every --interval simulated seconds.
   The INITIAL state already has --busy-frac of the fleet executing workloads at
   various completion percentages (5%–95% done), so waiting times are non-trivial
   from round 0 — exactly like a warm production system.
4. Each round, every node submits a bid whose price / CO2 / execution time are
   its base values perturbed by a small per-round jitter. The SAME jitter draws
   are shown to every algorithm. Each algorithm keeps its OWN busy schedule
   (its past winners stay busy for waiting+execution), seeded identically, and
   the harness stamps waiting_time_s on each bid from that schedule the same way
   the live orchestrator does.
5. Bids whose waiting time exceeds --max-wait are excluded before any algorithm
   ranks them (the client's hard constraint). Rounds where nobody qualifies are
   counted as "no winner".
6. For each method, accumulates cost / CO2 / waiting / time-to-completion of the
   chosen winner per round and writes JSON results.

Run:
    venv/bin/python api/run_algorithm_experiment.py
    venv/bin/python api/run_algorithm_experiment.py --nodes 2000 --rounds 1000
    venv/bin/python api/run_algorithm_experiment.py --mode time --max-wait 300
"""
import argparse
import json
import random
from pathlib import Path

import resources1
import test_pb2

HERE    = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "test/fixtures/worker/bids_fixture.json"
RESULTS = HERE / "algorithm_experiment_results.json"

# Methods under test. "auction" is ours; the rest are baselines we beat.
METHODS = ["auction", "round_robin"]


def build_fleet(fixture, n_nodes, rng):
    """Resample the real fixture nodes into a fleet of `n_nodes` distinct nodes.

    Each generated node keeps a real (price, co2, execution_time) triple as its
    baseline and gets a fresh, sortable IP so round robin has a stable rotation
    order.
    """
    templates = list(fixture["bids"].values())
    fleet = []
    for i in range(n_nodes):
        t = rng.choice(templates)
        fleet.append({
            "ip":         f"10.{(i // 65536) % 256}.{(i // 256) % 256}.{i % 256}#{i:05d}",
            "base_price": float(t["total_price"]),
            "base_co2":   float(t["total_co2_g"]),
            "base_time":  float(t["execution_time_s"]),
            "cpu":        t["cpu"],
            "location":   t["location"],
        })
    return fleet


def seed_initial_busy(fleet, busy_frac, rng):
    """Initial state: a fraction of the fleet is already mid-execution.

    Each busy node is somewhere between 5% and 95% through a workload sized like
    its own typical one, so remaining times span nearly-done to barely-started.
    Returns {ip: sim_ts_when_free} relative to simulated time t=0.
    """
    busy_until = {}
    for node in fleet:
        if rng.random() >= busy_frac:
            continue
        completion_pct = rng.uniform(5.0, 95.0)
        busy_until[node["ip"]] = node["base_time"] * (1.0 - completion_pct / 100.0)
    return busy_until


def round_bids(fleet, sigma, rng):
    """Build one round's bid list: each node's base values jittered lognormally.

    Returns a list of test_pb2.Bid — the same objects every method ranks this
    round, so all algorithms decide over identical (price, co2, exec-time)
    draws. waiting_time_s is stamped per method just before ranking, because
    each method's past winners give it a different busy schedule.
    """
    bids = []
    for node in fleet:
        price     = node["base_price"] * rng.lognormvariate(0.0, sigma)
        co2       = node["base_co2"]   * rng.lognormvariate(0.0, sigma)
        exec_time = node["base_time"]  * rng.lognormvariate(0.0, sigma)
        bids.append(test_pb2.Bid(
            price=price,
            total_co2_g=co2,
            expected_time=exec_time,
            server=test_pb2.IpAddr(address=node["ip"]),
            cpu_model=node["cpu"],
            location=node["location"],
        ))
    return bids


def run(n_nodes, n_rounds, sigma, seed, mode, busy_frac, max_wait, interval):
    rng = random.Random(seed)
    fixture = json.loads(FIXTURE.read_text())
    fleet = build_fleet(fixture, n_nodes, rng)

    # Every method starts from the SAME warm state; afterwards each schedule
    # evolves from that method's own winners (a winner is busy from award time
    # until waiting + execution have elapsed).
    initial_busy = seed_initial_busy(fleet, busy_frac, rng)
    schedule = {m: dict(initial_busy) for m in METHODS}

    METRICS = ("bid_price", "final_price", "co2", "waiting_s", "exec_s", "completion_s")
    acc = {m: dict.fromkeys(METRICS, 0.0) | {"decided": 0, "no_winner": 0}
           for m in METHODS}

    for r in range(n_rounds):
        t = r * interval  # simulated arrival time of this auction
        bids = round_bids(fleet, sigma, rng)  # identical draws for every method
        for m in METHODS:
            sched = schedule[m]
            # Orchestrator-equivalent stamping: remaining busy time at t.
            for b in bids:
                b.waiting_time_s = max(0.0, sched.get(b.server.address, 0.0) - t)
            res = resources1.determine_winner(
                bids, method=m, mode=mode, rr_index=r, max_waiting_time=max_wait)
            if not res.winner:
                acc[m]["no_winner"] += 1
                continue
            acc[m]["decided"]      += 1
            acc[m]["bid_price"]    += res.bid_price
            acc[m]["final_price"]  += res.final_price
            acc[m]["co2"]          += res.winner_total_co2_g
            acc[m]["waiting_s"]    += res.winner_waiting_time
            acc[m]["exec_s"]       += res.winner_expected_time
            acc[m]["completion_s"] += res.winner_waiting_time + res.winner_expected_time
            sched[res.winner] = t + res.winner_waiting_time + res.winner_expected_time

    summary = {}
    for m in METHODS:
        a = acc[m]
        n = a["decided"] or 1  # avoid /0 when every round was filtered out
        summary[m] = {
            "decided_rounds":     a["decided"],
            "no_winner_rounds":   a["no_winner"],
            "total_bid_price":    a["bid_price"],
            "total_final_price":  a["final_price"],
            "total_co2_g":        a["co2"],
            "mean_bid_price":     a["bid_price"] / n,
            "mean_final_price":   a["final_price"] / n,
            "mean_co2_g":         a["co2"] / n,
            "mean_waiting_s":     a["waiting_s"] / n,
            "mean_exec_s":        a["exec_s"] / n,
            "mean_completion_s":  a["completion_s"] / n,
        }

    remaining = sorted(initial_busy.values())
    return {
        "config": {
            "nodes": n_nodes, "rounds": n_rounds, "jitter_sigma": sigma,
            "seed": seed, "auction_mode": mode, "methods": METHODS,
            "busy_frac": busy_frac, "max_wait_s": max_wait, "interval_s": interval,
            "initial_busy": {
                "count": len(remaining),
                "remaining_s_min":  remaining[0] if remaining else 0.0,
                "remaining_s_mean": (sum(remaining) / len(remaining)) if remaining else 0.0,
                "remaining_s_max":  remaining[-1] if remaining else 0.0,
            },
        },
        "summary": summary,
    }


def report(out):
    cfg, summary = out["config"], out["summary"]
    base = "auction"  # our algorithm is the reference everything is compared to

    print(f"\n=== Winner-determination comparison ===")
    print(f"fleet={cfg['nodes']} nodes  rounds={cfg['rounds']}  "
          f"jitter_sigma={cfg['jitter_sigma']}  auction_mode={cfg['auction_mode']}  "
          f"seed={cfg['seed']}")
    ib = cfg["initial_busy"]
    print(f"warm start: {ib['count']} nodes pre-busy "
          f"(remaining {ib['remaining_s_min']:.0f}–{ib['remaining_s_max']:.0f}s, "
          f"mean {ib['remaining_s_mean']:.0f}s)  "
          f"max_wait={cfg['max_wait_s'] or 'off'}  interval={cfg['interval_s']}s")
    print(f"(cost = price paid to run one workload; completion = wait + execution; "
          f"lower is better)\n")

    header = (f"{'method':<14}{'mean cost/run':>15}{'vs ours':>10}{'mean CO2 g':>12}"
              f"{'mean wait s':>13}{'mean compl s':>14}{'no-winner':>11}")
    print(header)
    print("-" * len(header))
    base_cost = summary[base]["mean_final_price"]
    for m in METHODS:
        s = summary[m]
        ratio = s["mean_final_price"] / base_cost if base_cost else float("inf")
        tag = "  <- ours" if m == base else ""
        print(f"{m:<14}{s['mean_final_price']:>15.6f}{ratio:>9.2f}x{s['mean_co2_g']:>12.2f}"
              f"{s['mean_waiting_s']:>13.1f}{s['mean_completion_s']:>14.1f}"
              f"{s['no_winner_rounds']:>11}{tag}")

    rr = summary.get("round_robin")
    if rr and base_cost:
        overpay = (rr["mean_final_price"] / base_cost - 1.0) * 100.0
        print(f"\n>> Round robin costs {rr['mean_final_price']/base_cost:.2f}x as much as our "
              f"algorithm — {overpay:.0f}% more expensive per workload.")
        print(f">> Over {cfg['rounds']} workloads: ours pays "
              f"{summary[base]['total_final_price']:.2f} vs round robin "
              f"{rr['total_final_price']:.2f} "
              f"(saving {rr['total_final_price']-summary[base]['total_final_price']:.2f}).")
    if rr and cfg["auction_mode"] == "time" and summary[base]["mean_completion_s"]:
        speedup = rr["mean_completion_s"] / summary[base]["mean_completion_s"]
        print(f">> Time mode: ours completes a workload in "
              f"{summary[base]['mean_completion_s']:.1f}s on average "
              f"(wait {summary[base]['mean_waiting_s']:.1f}s + exec "
              f"{summary[base]['mean_exec_s']:.1f}s) vs round robin "
              f"{rr['mean_completion_s']:.1f}s — {speedup:.2f}x faster.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nodes",  type=int,   default=1000, help="fleet size (bids per auction)")
    ap.add_argument("--rounds", type=int,   default=500,  help="number of auctions/workloads")
    ap.add_argument("--sigma",  type=float, default=0.15, help="lognormal per-round price/CO2/time jitter")
    ap.add_argument("--seed",   type=int,   default=42,   help="RNG seed (reproducibility)")
    ap.add_argument("--mode",   type=str,   default="price",
                    choices=["price", "co2", "time", "hybrid"],
                    help="objective for the auction method")
    ap.add_argument("--busy-frac", type=float, default=0.3,
                    help="fraction of the fleet already executing a workload at t=0")
    ap.add_argument("--max-wait",  type=float, default=0.0,
                    help="client max waiting time in s before execution starts "
                         "(bids above it are excluded; <=0 disables)")
    ap.add_argument("--interval",  type=float, default=60.0,
                    help="simulated seconds between consecutive auctions")
    args = ap.parse_args()

    out = run(args.nodes, args.rounds, args.sigma, args.seed, args.mode,
              args.busy_frac, args.max_wait, args.interval)
    report(out)
    RESULTS.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nWrote {RESULTS}")


if __name__ == "__main__":
    main()
