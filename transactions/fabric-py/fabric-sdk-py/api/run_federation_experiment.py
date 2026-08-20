"""Federation-scale offline experiment suite (T23–T26, results for T33).

Four phases over the same simulated federation, all driving the PRODUCTION
allocator/validator/settlement code in resources1.py:

  oracle    (T23, RQ3): every policy decides on TRUE attribute values.
            Compares our multi-attribute auction (all weight profiles) with
            round-robin / random / least-loaded / fastest-exec baselines
            across federation sizes and seeds. Isolates scheduler quality
            from predictor quality.
  noise     (T24, RQ4): allocation decides on PREDICTED = TRUE x lognormal
            error (plus optimistic-bias variants); outcomes are accounted on
            TRUE values. Reports regret vs the oracle phase and deadline
            misses.
  strategic (T25, RQ5): a fraction of nodes under-quotes price by factor m
            (modeled as the L3-only attack: scaled power/price with a
            consistent chain, so L1/L2 pass by construction — the naive
            price-only lie is already rejected 100% by L1, unit-tested).
            Compares enforcement OFF vs ON (escrow reconciliation, penalties,
            reputation eligibility) and sweeps tau/k for the -EV frontier.
  ablation  (T26): removes one mechanism at a time from the full system:
            confirmation (vs stale winners), queue estimate, carbon
            objective, transfer term, reputation.

Simulation model
----------------
Node bases come from the committed 50-bid fixture (real find_price outputs);
fleets resample them. Per round, TRUE values = base x lognormal(sigma_true)
(environment variation); the winner's realized cost IS its true cost. Warm
start: a busy fraction is mid-execution at t=0. Waiting times are stamped per
policy from that policy's own schedule, exactly like the live orchestrator.

Run:  venv/bin/python api/run_federation_experiment.py            # all phases
      venv/bin/python api/run_federation_experiment.py --phase oracle
Writes api/federation_experiment_results.json.
"""

import argparse
import json
import math
import random
from pathlib import Path
from statistics import mean, stdev

import resources1
import test_pb2

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "test/fixtures/worker/bids_fixture.json"
RESULTS = HERE / "federation_experiment_results.json"

SIGMA_TRUE = 0.15           # per-round environment variation of true values
POLICIES = [
    ("auction", "price"), ("auction", "co2"), ("auction", "time"),
    ("auction", "energy"), ("auction", "balanced"),
    ("round_robin", "price"), ("random", "price"),
    ("least_loaded", "price"), ("fastest_exec", "price"),
]


# ──────────────────────────── fleet construction ────────────────────────────

def build_fleet(fixture, n_nodes, rng):
    templates = list(fixture["bids"].values())
    fleet = []
    for i in range(n_nodes):
        t = rng.choice(templates)
        fleet.append({
            "ip": f"10.{(i // 65536) % 256}.{(i // 256) % 256}.{i % 256}#{i:05d}",
            "base_price": float(t["total_price"]),
            "base_co2": float(t["operational_co2_g"]),
            "base_energy": float(t["facility_energy_kwh"]),
            "base_time": float(t["execution_time_s"]),
            "pue": float(t["pue"]),
            "elec": float(t["electricity_price_per_kwh"]),
            "cpu": t["cpu"],
            "location": t["location"],
        })
    return fleet


def seed_initial_busy(fleet, busy_frac, rng):
    busy_until = {}
    for node in fleet:
        if rng.random() >= busy_frac:
            continue
        completion_pct = rng.uniform(5.0, 95.0)
        busy_until[node["ip"]] = node["base_time"] * (1.0 - completion_pct / 100.0)
    return busy_until


def draw_true_values(fleet, rng):
    """Per-round TRUE attribute values: base x lognormal(SIGMA_TRUE)."""
    true = {}
    for node in fleet:
        f = rng.lognormvariate(0.0, SIGMA_TRUE)
        true[node["ip"]] = {
            "price": node["base_price"] * f,
            "co2": node["base_co2"] * f,
            "energy": node["base_energy"] * f,
            "time": node["base_time"] * rng.lognormvariate(0.0, SIGMA_TRUE),
        }
    return true


def build_bids(fleet, true, pred_sigma, pred_bias, rng, dishonest=None,
               under_quote=1.0):
    """One round's bid list. Bids carry PREDICTED values (true x lognormal
    prediction error x bias); `dishonest` nodes additionally scale their
    quoted price/power chain by `under_quote` (consistent chain: passes
    L1/L2, detectable only at L3)."""
    dishonest = dishonest or set()
    bids = []
    for node in fleet:
        t = true[node["ip"]]
        def perr():
            return rng.lognormvariate(0.0, pred_sigma) * pred_bias if pred_sigma > 0 else 1.0
        price = t["price"] * perr()
        co2 = t["co2"] * perr()
        energy = t["energy"] * perr()
        etime = t["time"] * perr()
        if node["ip"] in dishonest:
            price *= under_quote
            co2 *= under_quote
            energy *= under_quote
        bids.append(test_pb2.Bid(
            price=price,
            operational_co2_g=co2,
            total_co2_g=co2,
            facility_energy_kwh=energy,
            expected_time=etime,
            server=test_pb2.IpAddr(address=node["ip"]),
            cpu_model=node["cpu"],
            location=node["location"],
            pue=node["pue"],
            electricity_price_per_kwh=node["elec"],
            image_cached=True,
        ))
    return bids


# ──────────────────────────── metrics ────────────────────────────

def hhi(win_counts):
    total = sum(win_counts.values())
    if not total:
        return 0.0
    return sum((c / total) ** 2 for c in win_counts.values())


def jain(win_counts, n_nodes):
    xs = list(win_counts.values()) + [0] * (n_nodes - len(win_counts))
    s, s2 = sum(xs), sum(x * x for x in xs)
    return (s * s) / (len(xs) * s2) if s2 > 0 else 1.0


def p95(xs):
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(int(math.ceil(0.95 * len(xs))) - 1, len(xs) - 1)]


def ci95(values):
    if len(values) < 2:
        return 0.0
    return 1.96 * stdev(values) / math.sqrt(len(values))


def make_report(wid, addr, duration, energy_kwh):
    return test_pb2.ExecutionReport(
        workload_id=wid, address=addr, exec_duration_s=duration,
        exit_code=0, energy_available=True, rapl_energy_kwh=energy_kwh)


# ──────────────────────────── core round loop ────────────────────────────

def run_scenario(fleet, n_rounds, interval, seed, method, mode,
                 pred_sigma=0.0, pred_bias=1.0, deadline_s=0.0,
                 dishonest=None, under_quote=1.0, enforcement=False,
                 attack="underquote", use_queue=True, use_transfer=True,
                 uncached_frac=0.0, p_stale=0.0, confirmation=True,
                 busy_frac=0.3):
    """Simulate one (policy, scenario) timeline; return per-round metrics.

    Outcomes are ALWAYS accounted on TRUE values; predictions/dishonesty only
    influence who wins and what settlement follows.
    """
    rng = random.Random(seed)
    schedule = dict(seed_initial_busy(fleet, busy_frac, rng))
    reputation = {}
    cfg = resources1.load_config()

    m = {
        "completion": [], "waiting": [], "cost_client": [], "co2": [],
        "energy": [], "deadline_miss": 0, "no_winner": 0, "decided": 0,
        "stale_failures": 0, "fallbacks": 0, "nondelivery_rounds": 0,
        "wins": {}, "states": {}, "false_pos": 0,
        "node_net": {}, "node_true_cost": {}, "dishonest_wins": 0,
    }

    for r in range(n_rounds):
        t = r * interval
        true = draw_true_values(fleet, rng)
        bids = build_bids(fleet, true, pred_sigma, pred_bias, rng,
                          dishonest, under_quote)

        # Transfer term: `uncached` nodes truly pay a pull this round. The
        # ranking sees it only when the term is enabled (use_transfer); TRUE
        # completion accounting always includes it.
        uncached = ({n["ip"] for n in fleet if rng.random() < uncached_frac}
                    if uncached_frac > 0 else set())
        for b in bids:
            b.image_cached = not (b.server.address in uncached and use_transfer)
        # Queue stamping (or its ablation, which hides waiting from ranking).
        for b in bids:
            wait_true = max(0.0, schedule.get(b.server.address, 0.0) - t)
            b.waiting_time_s = wait_true if use_queue else 0.0

        # Reputation eligibility gate (enforcement ON only).
        pool = bids
        if enforcement:
            pool = [b for b in bids
                    if resources1.reputation_eligible(
                        reputation.get(b.server.address, cfg["reputation"]["init"]))]

        stale = {n["ip"] for n in fleet if rng.random() < p_stale} if p_stale else set()

        auction_id = f"r{r}"
        res = None
        candidates = list(pool)
        while candidates:
            res = resources1.determine_winner(
                candidates, method=method, mode=mode, rr_index=r,
                deadline_s=deadline_s,
                auction_id=auction_id, reputation=reputation)
            if not res.winner:
                break
            if res.winner in stale:
                if confirmation:
                    m["fallbacks"] += 1
                    candidates = [b for b in candidates
                                  if b.server.address != res.winner]
                    res = None
                    continue
                else:
                    # No confirmation step: the stale award simply fails.
                    m["stale_failures"] += 1
                    res = test_pb2.AuctionResult(winner="")
            break

        if res is None or not res.winner:
            m["no_winner"] += 1
            continue

        w = res.winner
        tw = true[w]
        winner_bid = next(b for b in bids if b.server.address == w)
        node = next(n for n in fleet if n["ip"] == w)
        if w in (dishonest or set()):
            m["dishonest_wins"] += 1

        # T5 attack: the winner collects the award and never executes. Under
        # the OLD protocol (enforcement off = immediate payment) the attacker
        # keeps final_price at zero cost; under escrow+reconciliation the
        # non-delivery deadline refunds the client and slashes the stake.
        if attack == "nondelivery" and w in (dishonest or set()):
            m["nondelivery_rounds"] += 1
            m["decided"] += 1
            m["wins"][w] = m["wins"].get(w, 0) + 1
            if enforcement:
                decision = resources1.reconcile(winner_bid, None, res.final_price)
                m["states"][decision["state"]] = m["states"].get(decision["state"], 0) + 1
                m["cost_client"].append(res.final_price - decision["refund_client"])
                m["node_net"][w] = (m["node_net"].get(w, 0.0)
                                    + decision["pay_node"] - decision["slash"])
                rep_prev = reputation.get(w, cfg["reputation"]["init"])
                reputation[w] = resources1.update_reputation(rep_prev,
                                                             decision["abs_delta"])
                for ip in list(reputation):
                    reputation[ip] = resources1.decay_reputation(reputation[ip])
            else:
                m["cost_client"].append(res.final_price)  # client paid, no service
                m["node_net"][w] = m["node_net"].get(w, 0.0) + res.final_price
            continue

        wait_true = max(0.0, schedule.get(w, 0.0) - t)
        completion_true = wait_true + tw["time"]
        if w in uncached:
            # A truly-uncached winner pays the pull whether or not ranking saw it.
            pull_probe = test_pb2.Bid(image_cached=False)
            completion_true += resources1.transfer_time_s(pull_probe)
        m["decided"] += 1
        m["completion"].append(completion_true)
        m["waiting"].append(wait_true)
        m["co2"].append(tw["co2"])
        m["energy"].append(tw["energy"])
        m["wins"][w] = m["wins"].get(w, 0) + 1
        if deadline_s > 0 and completion_true > deadline_s:
            m["deadline_miss"] += 1
        schedule[w] = t + completion_true
        m["node_true_cost"][w] = m["node_true_cost"].get(w, 0.0) + tw["price"]

        if enforcement:
            # Realized energy chosen so realized cost == TRUE cost, i.e. the
            # production reconcile() sees exactly the simulated ground truth.
            report = make_report(auction_id, w, tw["time"],
                                 tw["price"] / (node["pue"] * node["elec"]))
            decision = resources1.reconcile(winner_bid, report, res.final_price)
            m["states"][decision["state"]] = m["states"].get(decision["state"], 0) + 1
            if decision["state"] == "SETTLED_PENALIZED" and w not in (dishonest or set()):
                m["false_pos"] += 1
            m["cost_client"].append(res.final_price - decision["refund_client"])
            m["node_net"][w] = (m["node_net"].get(w, 0.0)
                                + decision["pay_node"] - decision["slash"])
            rep_prev = reputation.get(w, cfg["reputation"]["init"])
            reputation[w] = resources1.update_reputation(rep_prev, decision["abs_delta"])
        else:
            m["cost_client"].append(res.final_price)
            m["node_net"][w] = m["node_net"].get(w, 0.0) + res.final_price

        if enforcement:
            for ip in list(reputation):
                reputation[ip] = resources1.decay_reputation(reputation[ip])

    return m


def summarize(m, fleet_size):
    return {
        "decided": m["decided"],
        "no_winner": m["no_winner"],
        "mean_completion_s": round(mean(m["completion"]), 2) if m["completion"] else None,
        "p95_completion_s": round(p95(m["completion"]), 2) if m["completion"] else None,
        "mean_waiting_s": round(mean(m["waiting"]), 2) if m["waiting"] else None,
        "mean_client_cost": round(mean(m["cost_client"]), 6) if m["cost_client"] else None,
        "mean_co2_g": round(mean(m["co2"]), 4) if m["co2"] else None,
        "mean_energy_kwh": round(mean(m["energy"]), 6) if m["energy"] else None,
        "deadline_miss": m["deadline_miss"],
        "stale_failures": m["stale_failures"],
        "fallbacks": m["fallbacks"],
        "nondelivery_rounds": m["nondelivery_rounds"],
        "hhi": round(hhi(m["wins"]), 4),
        "jain": round(jain(m["wins"], fleet_size), 4),
        "dishonest_wins": m["dishonest_wins"],
        "false_positive_penalties": m["false_pos"],
        "settlement_states": m["states"],
    }


def agg_over_seeds(per_seed):
    """mean ± 95% CI across seeds for the numeric fields.

    The raw per-seed observations are kept under "_per_seed" (in seed order)
    so seed-level values and alternative CI methods can be computed without
    re-running the simulation.
    """
    out = {"_per_seed": per_seed}
    keys = [k for k, v in per_seed[0].items() if isinstance(v, (int, float)) and v is not None]
    for k in keys:
        vals = [s[k] for s in per_seed if s[k] is not None]
        if not vals:
            continue
        out[k] = {"mean": round(mean(vals), 6), "ci95": round(ci95(vals), 6)}
    return out


# ──────────────────────────── phases ────────────────────────────

def phase_oracle(fixture, sizes, seeds, rounds, interval):
    print("\n═══ ORACLE PHASE (T23): true values, policy comparison ═══")
    results = {}
    for n_nodes in sizes:
        results[str(n_nodes)] = {}
        for method, mode in POLICIES:
            label = f"{method}:{mode}" if method == "auction" else method
            per_seed = []
            for seed in seeds:
                rng = random.Random(seed)
                fleet = build_fleet(fixture, n_nodes, rng)
                m = run_scenario(fleet, rounds, interval, seed + 1, method, mode)
                per_seed.append(summarize(m, n_nodes))
            results[str(n_nodes)][label] = agg_over_seeds(per_seed)
        # console: cost + completion of ours vs baselines at this size
        ours = results[str(n_nodes)]["auction:balanced"]
        rr = results[str(n_nodes)]["round_robin"]
        print(f"  N={n_nodes}: balanced cost {ours['mean_client_cost']['mean']:.4f} "
              f"vs round-robin {rr['mean_client_cost']['mean']:.4f}; "
              f"completion {ours['mean_completion_s']['mean']:.0f}s "
              f"vs {rr['mean_completion_s']['mean']:.0f}s")
    return results


def phase_noise(fixture, seeds, rounds, interval, n_nodes):
    print("\n═══ NOISE PHASE (T24): prediction error, regret vs oracle ═══")
    results = {}
    grid = [(0.0, 1.0),                     # in-phase oracle reference
            (0.15, 1.0), (0.30, 1.0), (0.50, 1.0),
            (0.30, 0.8)]                    # bias<1 = systematically optimistic
    # Deadline for miss counting: 2x the fixture median completion scale.
    fleet_probe = build_fleet(fixture, n_nodes, random.Random(0))
    deadline = 2.0 * sorted(n["base_time"] for n in fleet_probe)[n_nodes // 2]
    modes = ["price", "time", "balanced"]
    for sigma, bias in grid:
        key = f"sigma={sigma}|bias={bias}"
        results[key] = {}
        for mode in modes:
            per_seed = []
            for seed in seeds:
                rng = random.Random(seed)
                fleet = build_fleet(fixture, n_nodes, rng)
                m = run_scenario(fleet, rounds, interval, seed + 1, "auction", mode,
                                 pred_sigma=sigma, pred_bias=bias,
                                 deadline_s=deadline)
                per_seed.append(summarize(m, n_nodes))
            results[key][mode] = agg_over_seeds(per_seed)
    # Regret of every noisy cell vs the sigma=0 in-phase oracle (same fleets).
    oracle_key = "sigma=0.0|bias=1.0"
    for key, per_mode in results.items():
        if key == oracle_key:
            continue
        for mode in modes:
            agg = per_mode[mode]
            o = results[oracle_key][mode]
            agg["regret_cost_pct"] = round(
                (agg["mean_client_cost"]["mean"] / o["mean_client_cost"]["mean"]
                 - 1.0) * 100, 2)
            agg["regret_completion_pct"] = round(
                (agg["mean_completion_s"]["mean"] / o["mean_completion_s"]["mean"]
                 - 1.0) * 100, 2)
        b = per_mode["balanced"]
        print(f"  {key}: balanced regret cost {b['regret_cost_pct']:+.1f}%, "
              f"completion {b['regret_completion_pct']:+.1f}%, "
              f"deadline misses {b['deadline_miss']['mean']:.1f}")
    return {"deadline_s": deadline, "n_nodes": n_nodes, "grid": results}


def phase_strategic(fixture, seeds, rounds, interval, n_nodes):
    print("\n═══ STRATEGIC PHASE (T25): dishonest bidding, enforcement OFF vs ON ═══")
    # Honest bids carry the calibrated honest-noise scale, so tau's
    # false-positive rate on honest winners is exercised, not assumed.
    HONEST_SIGMA = 0.15
    results = {"scenarios": {}, "tau_k_sweep": {}}

    def one(key, frac, enforcement, attack, m_factor):
        per_seed = []
        for seed in seeds:
            rng = random.Random(seed)
            fleet = build_fleet(fixture, n_nodes, rng)
            dis = {n["ip"] for n in fleet if rng.random() < frac}
            m = run_scenario(fleet, rounds, interval, seed + 1,
                             "auction", "price", pred_sigma=HONEST_SIGMA,
                             dishonest=dis, under_quote=m_factor,
                             enforcement=enforcement, attack=attack)
            s = summarize(m, n_nodes)
            dis_net = sum(v for k, v in m["node_net"].items() if k in dis) \
                - sum(v for k, v in m["node_true_cost"].items() if k in dis)
            hon_net = sum(v for k, v in m["node_net"].items() if k not in dis) \
                - sum(v for k, v in m["node_true_cost"].items() if k not in dis)
            s["dishonest_net_utility"] = round(dis_net, 4)
            s["honest_net_utility"] = round(hon_net, 4)
            s["dishonest_win_share"] = round(m["dishonest_wins"] / max(m["decided"], 1), 4)
            s["client_total_cost"] = round(sum(m["cost_client"]), 4)
            per_seed.append(s)
        results["scenarios"][key] = agg_over_seeds(per_seed)

    for frac in (0.1, 0.3):
        for m_factor in (0.5, 0.7):
            for enforcement in (False, True):
                one(f"underquote|f={frac}|m={m_factor}|enf={'on' if enforcement else 'off'}",
                    frac, enforcement, "underquote", m_factor)
    for frac in (0.1, 0.3):
        for enforcement in (False, True):
            one(f"nondelivery|f={frac}|enf={'on' if enforcement else 'off'}",
                frac, enforcement, "nondelivery", 0.5)

    for key in ("underquote|f=0.3|m=0.5|enf=off", "underquote|f=0.3|m=0.5|enf=on",
                "nondelivery|f=0.3|enf=off", "nondelivery|f=0.3|enf=on"):
        r = results["scenarios"][key]
        print(f"  {key}: dishonest win share {r['dishonest_win_share']['mean']:.2f}, "
              f"dishonest net utility {r['dishonest_net_utility']['mean']:+.4f}, "
              f"client total cost {r['client_total_cost']['mean']:.3f}, "
              f"false-pos penalties {r['false_positive_penalties']['mean']:.1f}")

    # tau/k sweep at f=0.3, m=0.5, enforcement on: the -EV frontier.
    base_cfg = json.loads(json.dumps(resources1.load_config()))
    for tau in (0.10, base_cfg["settlement"]["tau"], 0.50):
        for k in (0.5, 1.0, 2.0):
            key = f"tau={tau}|k={k}"
            resources1._config_cache = json.loads(json.dumps(base_cfg))
            resources1._config_cache["settlement"]["tau"] = tau
            resources1._config_cache["settlement"]["k"] = k
            # Keep the calibration invariant: neutral reputation starts AT tau
            # (otherwise a small tau puts the eligibility bar below init and
            # bars every node from round 0).
            resources1._config_cache["reputation"]["init"] = tau
            per_seed = []
            for seed in seeds[:3]:
                rng = random.Random(seed)
                fleet = build_fleet(fixture, n_nodes, rng)
                dis = {n["ip"] for n in fleet if rng.random() < 0.3}
                m = run_scenario(fleet, rounds, interval, seed + 1,
                                 "auction", "price", pred_sigma=0.15,
                                 dishonest=dis, under_quote=0.5,
                                 enforcement=True)
                dis_net = sum(v for kk, v in m["node_net"].items() if kk in dis) \
                    - sum(v for kk, v in m["node_true_cost"].items() if kk in dis)
                per_seed.append({"dishonest_net_utility": round(dis_net, 4),
                                 "false_positive_penalties": m["false_pos"]})
            results["tau_k_sweep"][key] = agg_over_seeds(per_seed)
    resources1._config_cache = base_cfg  # restore calibrated config
    return results


def phase_ablation(fixture, seeds, rounds, interval, n_nodes):
    print("\n═══ ABLATION PHASE (T26): remove one mechanism at a time ═══")
    results = {}
    configs = {
        "full": {},
        "no_confirmation": {"p_stale": 0.15, "confirmation": False},
        "with_confirmation_under_staleness": {"p_stale": 0.15, "confirmation": True},
        "no_queue_estimate": {"use_queue": False},
        "no_transfer_term": {"uncached_frac": 0.5, "use_transfer": False},
        "with_transfer_term_under_uncached": {"uncached_frac": 0.5, "use_transfer": True},
    }
    for label, kw in configs.items():
        per_seed = []
        for seed in seeds:
            rng = random.Random(seed)
            fleet = build_fleet(fixture, n_nodes, rng)
            m = run_scenario(fleet, rounds, interval, seed + 1, "auction",
                             "balanced", **kw)
            per_seed.append(summarize(m, n_nodes))
        results[label] = agg_over_seeds(per_seed)

    # no_carbon: balanced minus the carbon objective, weights renormalized.
    per_seed = []
    for seed in seeds:
        rng = random.Random(seed)
        fleet = build_fleet(fixture, n_nodes, rng)
        m = run_scenario(fleet, rounds, interval, seed + 1, "auction", "weighted_nc")
        per_seed.append(summarize(m, n_nodes))
    # (weighted_nc is registered below before scenarios run)
    results["no_carbon_objective"] = agg_over_seeds(per_seed)

    full, nq = results["full"], results["no_queue_estimate"]
    print(f"  full completion {full['mean_completion_s']['mean']:.0f}s vs "
          f"no-queue {nq['mean_completion_s']['mean']:.0f}s")
    nc, wc = results["no_confirmation"], results["with_confirmation_under_staleness"]
    print(f"  15% stale winners: {nc['stale_failures']['mean']:.0f} failed rounds "
          f"without confirmation vs {wc['stale_failures']['mean']:.0f} with "
          f"(fallbacks {wc['fallbacks']['mean']:.0f})")
    print(f"  no-carbon co2 {results['no_carbon_objective']['mean_co2_g']['mean']:.2f}g "
          f"vs full {full['mean_co2_g']['mean']:.2f}g")
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--phase", default="all",
                    choices=["all", "oracle", "noise", "strategic", "ablation"])
    ap.add_argument("--rounds", type=int, default=300)
    ap.add_argument("--interval", type=float, default=60.0)
    ap.add_argument("--sizes", type=int, nargs="+", default=[10, 50, 100])
    ap.add_argument("--noise-nodes", type=int, default=50)
    ap.add_argument("--seeds", type=int, nargs="+", default=[11, 22, 33, 44, 55])
    args = ap.parse_args()

    # Register the no-carbon weight profile used by the ablation phase.
    resources1.PRESET_WEIGHTS["weighted_nc"] = (1/3, 1/3, 0.0, 1/3)

    fixture = json.loads(FIXTURE.read_text())
    # Merge into an existing results file so single-phase re-runs keep the
    # other phases' results.
    out = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    out["config"] = {
        "rounds": args.rounds, "interval_s": args.interval,
        "sizes": args.sizes, "seeds": args.seeds,
        "sigma_true": SIGMA_TRUE, "policies": [f"{m}:{md}" for m, md in POLICIES],
        "auction_config": resources1.load_config(),
    }

    if args.phase in ("all", "oracle"):
        out["oracle"] = phase_oracle(fixture, args.sizes, args.seeds,
                                     args.rounds, args.interval)
    if args.phase in ("all", "noise"):
        out["noise"] = phase_noise(fixture, args.seeds, args.rounds,
                                   args.interval, args.noise_nodes)
    if args.phase in ("all", "strategic"):
        out["strategic"] = phase_strategic(fixture, args.seeds, args.rounds,
                                           args.interval, args.noise_nodes)
    if args.phase in ("all", "ablation"):
        out["ablation"] = phase_ablation(fixture, args.seeds, args.rounds,
                                         args.interval, args.noise_nodes)

    RESULTS.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nWrote {RESULTS}")


if __name__ == "__main__":
    main()
