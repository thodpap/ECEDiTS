# Copyright 2015 gRPC authors.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Winner determination, bid validation, and settlement for ECEDiTS.

Frozen allocation policy (paper §6, T15/T16):
  - Multi-attribute score S = w_F·F̃ + w_E·Ẽ + w_C·C̃ + w_b·b̃ over
    fixed-service-bound-normalized completion time, facility energy,
    OPERATIONAL emissions (embodied is reported, never ranked — T13), and
    price. Named auction modes are preset weight vectors over this score;
    "price" mode reduces exactly to the original reverse Vickrey.
  - Settlement is second-score: the winner is paid its critical price — the
    highest price it could have quoted and still won given the runner-up's
    score — clipped to the price bounds and never below its own bid.
    With one feasible bid or w_b = 0 the winner settles at its own bid
    (documented limitation; no reserve price).
  - Ties break deterministically: score, then earliest completion, then best
    reputation (lowest EWMA |deviation|), then sha256(auction_id|address).

Validation (T17) implements the two pre-auction layers of
api/BID_VERIFICATION_AND_PENALTIES.md; reconciliation and penalties (T18)
implement the post-execution layer. All functions here are pure so the
offline experiment harness exercises exactly the production logic.
"""

import hashlib
import json
import math
import os
import random
import statistics

import test_pb2
import reference_data as refdata

# ──────────────────────────── configuration ────────────────────────────

_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "auction_config.json")

# Fallback values when auction_config.json is absent; calibrate_auction.py
# writes the calibrated file and records how every number was derived.
DEFAULT_CONFIG = {
    "reference_version": None,
    "bounds": {
        "completion_s": [0.0, 10000.0],
        "facility_energy_kwh": [0.0, 1.0],
        "operational_co2_g": [0.0, 200.0],
        "price": [0.0, 0.2],
    },
    "transfer": {
        "default_bandwidth_mbps": 100.0,
        "default_image_size_bytes": 477288177,
    },
    "tie_epsilon": 1e-9,
    "validation": {
        "l1_rel_eps": 1e-3,
        "lookup_rel_eps": 1e-4,
        "time_band": 0.10,
        "power_band_kw": [0.005, 2.0],
        "outlier_mad_z": 3.5,
    },
    "settlement": {
        "tau": 0.28,
        "k": 1.0,
        "slash_cap_x_bid": 1.0,
        "stake": 0.05,
        "report_deadline_x": 3.0,
    },
    "reputation": {
        "init": 0.28,
        "alpha": 0.3,
        "bar_x_tau": 2.0,
        "decay": 0.98,
        "probation_stake_x": 2.0,
        "nondelivery_delta": 1.0,
    },
    "confirmation": {"timeout_s": 15.0},
}

_config_cache = None


def load_config(force=False):
    """Layered config: calibrated auction_config.json over built-in defaults."""
    global _config_cache
    if _config_cache is None or force:
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        if os.path.exists(_CONFIG_PATH):
            with open(_CONFIG_PATH) as f:
                file_cfg = json.load(f)
            for key, val in file_cfg.items():
                if isinstance(val, dict) and isinstance(cfg.get(key), dict):
                    cfg[key].update(val)
                else:
                    cfg[key] = val
        _config_cache = cfg
    return _config_cache


# Preference profiles (paper Table 4): (w_time, w_energy, w_co2, w_price).
PRESET_WEIGHTS = {
    "time":     (1.0, 0.0, 0.0, 0.0),
    "energy":   (0.0, 1.0, 0.0, 0.0),
    "co2":      (0.0, 0.0, 1.0, 0.0),
    "price":    (0.0, 0.0, 0.0, 1.0),
    "balanced": (0.25, 0.25, 0.25, 0.25),
    # Legacy alias: the old auction-relative price/CO2 hybrid is superseded by
    # the fixed-bound weighted score (T16); 50/50 keeps its intent.
    "hybrid":   (0.0, 0.0, 0.5, 0.5),
}


# ──────────────────────────── bid attributes ────────────────────────────

def transfer_time_s(bid, cfg=None):
    """Modeled image-transfer time (T14): 0 when cached, else size/bandwidth.

    Unknown size falls back to the configured default image size. This is a
    modeled estimate (configured bandwidth), not a measurement.
    """
    cfg = cfg or load_config()
    if bid.image_cached:
        return 0.0
    size = bid.image_size_bytes or int(cfg["transfer"]["default_image_size_bytes"])
    bw_bytes_s = cfg["transfer"]["default_bandwidth_mbps"] * 1e6 / 8.0
    return size / bw_bytes_s if bw_bytes_s > 0 else 0.0


def completion_s(bid, cfg=None):
    """Time-to-completion F̂ = Q̂ + T̂ + T̂_transfer (paper Eq. 3)."""
    return bid.waiting_time_s + bid.expected_time + transfer_time_s(bid, cfg)


def _norm(x, lo, hi):
    """Fixed-service-bound normalization with clipping (paper Eq. 4)."""
    if hi <= lo:
        return 0.0
    return min(max((x - lo) / (hi - lo), 0.0), 1.0)


def score_bid(bid, weights, cfg=None):
    """Allocation score, lower is better (paper Eq. 5).

    The carbon attribute is OPERATIONAL emissions only: the embodied term is
    too sensitive to lifetime/utilisation assumptions to rank on (T13).
    """
    cfg = cfg or load_config()
    b = cfg["bounds"]
    w_time, w_energy, w_co2, w_price = weights
    return (w_time * _norm(completion_s(bid, cfg), *b["completion_s"])
            + w_energy * _norm(bid.facility_energy_kwh, *b["facility_energy_kwh"])
            + w_co2 * _norm(bid.operational_co2_g, *b["operational_co2_g"])
            + w_price * _norm(bid.price, *b["price"]))


def _tie_hash(auction_id, address):
    return hashlib.sha256(f"{auction_id}|{address}".encode()).hexdigest()


def rank_bids(bids, weights, auction_id="", reputation=None, cfg=None):
    """Deterministic ranking: score, earliest completion, best reputation
    (lowest EWMA |deviation|), sha256(auction_id|address)."""
    cfg = cfg or load_config()
    rep = reputation or {}
    rep_default = cfg["reputation"]["init"]
    eps = cfg["tie_epsilon"]

    def key(b):
        s = score_bid(b, weights, cfg)
        bucket = round(s / eps) * eps if eps > 0 else s
        return (bucket,
                completion_s(b, cfg),
                rep.get(b.server.address, rep_default),
                _tie_hash(auction_id, b.server.address))

    return sorted(bids, key=key)


# ──────────────────────────── feasibility (T3) ────────────────────────────

def filter_by_max_waiting_time(bids, max_waiting_time=0.0):
    """Drop bids whose orchestrator-stamped waiting time exceeds the client's
    constraint. max_waiting_time <= 0 means no constraint."""
    if max_waiting_time is None or max_waiting_time <= 0:
        return list(bids)
    return [b for b in bids if b.waiting_time_s <= max_waiting_time]


def filter_feasible(bids, max_waiting_time=0.0, deadline_s=0.0, max_budget=0.0,
                    cfg=None):
    """Full feasibility pass (paper Alg. 1 line 2): waiting, deadline, budget.

    Returns (eligible, rejected_counts) where rejected_counts maps reason to
    the number of bids dropped for it.
    """
    cfg = cfg or load_config()
    rejected = {"max_waiting_time": 0, "deadline": 0, "budget": 0}
    eligible = []
    for b in bids:
        if max_waiting_time and max_waiting_time > 0 and b.waiting_time_s > max_waiting_time:
            rejected["max_waiting_time"] += 1
            continue
        if deadline_s and deadline_s > 0 and completion_s(b, cfg) > deadline_s:
            rejected["deadline"] += 1
            continue
        if max_budget and max_budget > 0 and b.price > max_budget:
            rejected["budget"] += 1
            continue
        eligible.append(b)
    return eligible, rejected


# ──────────────────────────── winner determination ────────────────────────────

def _result(winner, final_price, mode_label, score, msg, phase="awaiting_confirmation"):
    return test_pb2.AuctionResult(
        winner=winner.server.address,
        bid_price=winner.price,
        final_price=final_price,
        auction_mode=mode_label,
        winner_total_co2_g=winner.total_co2_g,
        winner_score=score,
        winner_expected_time=winner.expected_time,
        winner_waiting_time=winner.waiting_time_s,
        phase=phase,
        msg=msg)


def determine_winner_weighted(bids, weights, mode_label="weighted", auction_id="",
                              reputation=None, cfg=None):
    """Score-based allocation with critical-price (second-score) settlement.

    For w = (0,0,0,1) this reduces exactly to the reverse Vickrey rule: the
    critical price equals the runner-up's price.
    """
    cfg = cfg or load_config()
    ranked = rank_bids(bids, weights, auction_id, reputation, cfg)
    winner = ranked[0]
    winner_score = score_bid(winner, weights, cfg)
    w_price = weights[3]
    lo_b, hi_b = cfg["bounds"]["price"]

    if len(ranked) < 2 or w_price <= 0:
        # No runner-up score to derive a critical price from, or price carries
        # no weight: settle at the winner's own bid (frozen policy, documented).
        final_price = winner.price
        rule = "own-bid (single feasible bid)" if len(ranked) < 2 else "own-bid (w_price=0)"
    else:
        runner_up_score = score_bid(ranked[1], weights, cfg)
        non_price_score = winner_score - w_price * _norm(winner.price, lo_b, hi_b)
        crit_norm = min(max((runner_up_score - non_price_score) / w_price, 0.0), 1.0)
        crit_price = lo_b + crit_norm * (hi_b - lo_b)
        # The critical price is the highest price the winner could have quoted
        # and still won, so it is never below its own bid.
        final_price = max(winner.price, crit_price)
        rule = "critical price (second score)"

    return _result(
        winner, final_price, mode_label, winner_score,
        f"Winner {winner.server.address} under {mode_label} "
        f"(score {winner_score:.6f}); bid_price={winner.price}, "
        f"settles at {final_price} [{rule}]")


def determine_winner_auction(bids, mode="price", auction_id="", reputation=None,
                             weights=None):
    """OUR algorithm: multi-attribute procurement (T16).

    `mode` selects a preset weight vector (time / energy / co2 / price /
    balanced / hybrid); mode "weighted" uses the caller-supplied vector.
    """
    if mode == "weighted":
        if not weights or abs(sum(weights) - 1.0) > 1e-6:
            raise ValueError(f"weighted mode needs weights summing to 1, got {weights!r}")
        w = tuple(weights)
    elif mode in PRESET_WEIGHTS:
        w = PRESET_WEIGHTS[mode]
    else:
        raise ValueError(f"unknown auction mode: {mode!r}")
    return determine_winner_weighted(bids, w, mode, auction_id, reputation)


def determine_winner_round_robin(bids, rr_index=0):
    """Baseline: rotate across bidders ordered by address; pays own bid."""
    ordered = sorted(bids, key=lambda b: b.server.address)
    slot = rr_index % len(ordered)
    winner = ordered[slot]
    return _result(
        winner, winner.price, "round_robin", winner.price,
        f"Round-robin winner {winner.server.address} (slot {slot}/{len(ordered)}); "
        f"pays own price {winner.price}")


def determine_winner_random(bids, auction_id="", rr_index=0):
    """Baseline: uniformly random feasible bid; pays own bid. Seeded by
    (auction_id, rr_index) so runs are reproducible."""
    rng = random.Random(f"{auction_id}|{rr_index}")
    winner = rng.choice(sorted(bids, key=lambda b: b.server.address))
    return _result(winner, winner.price, "random", winner.price,
                   f"Random winner {winner.server.address}; pays own price {winner.price}")


def determine_winner_least_loaded(bids, auction_id=""):
    """Baseline: minimum orchestrator-stamped waiting time; pays own bid."""
    winner = min(bids, key=lambda b: (b.waiting_time_s, _tie_hash(auction_id, b.server.address)))
    return _result(winner, winner.price, "least_loaded", winner.waiting_time_s,
                   f"Least-loaded winner {winner.server.address} "
                   f"(waiting {winner.waiting_time_s:.1f}s); pays own price {winner.price}")


def determine_winner_fastest_exec(bids, auction_id=""):
    """Baseline: minimum predicted execution time, ignoring queues; pays own bid."""
    winner = min(bids, key=lambda b: (b.expected_time, _tie_hash(auction_id, b.server.address)))
    return _result(winner, winner.price, "fastest_exec", winner.expected_time,
                   f"Fastest-exec winner {winner.server.address} "
                   f"({winner.expected_time:.1f}s); pays own price {winner.price}")


def determine_winner(bids, method="auction", mode="price", rr_index=0,
                     max_waiting_time=0.0, deadline_s=0.0, max_budget=0.0,
                     auction_id="", reputation=None, weights=None):
    """Single dispatch the live server and the experiment harness both drive.

      - "auction"      : our multi-attribute procurement; `mode` picks the
                         weight profile ("weighted" uses `weights`).
      - "round_robin"  : rotating baseline (rr_index = round counter).
      - "random"       : random feasible baseline.
      - "least_loaded" : minimum waiting-time baseline.
      - "fastest_exec" : minimum predicted-runtime baseline.

    Feasibility (waiting / deadline / budget) applies before ANY strategy.
    """
    if not bids:
        return test_pb2.AuctionResult(
            winner="", bid_price=0, final_price=0, phase="unallocated",
            msg="No bids received", auction_mode=mode)

    eligible, rejected = filter_feasible(bids, max_waiting_time, deadline_s, max_budget)
    if not eligible:
        return test_pb2.AuctionResult(
            winner="", bid_price=0, final_price=0, phase="unallocated",
            msg=f"No eligible bids: {len(bids)} rejected ({rejected})",
            auction_mode=mode)

    if method == "auction":
        return determine_winner_auction(eligible, mode, auction_id, reputation, weights)
    elif method == "round_robin":
        return determine_winner_round_robin(eligible, rr_index)
    elif method == "random":
        return determine_winner_random(eligible, auction_id, rr_index)
    elif method == "least_loaded":
        return determine_winner_least_loaded(eligible, auction_id)
    elif method == "fastest_exec":
        return determine_winner_fastest_exec(eligible, auction_id)
    else:
        raise ValueError(f"unknown winner-determination method: {method!r}")


def run_auction(bids, mode="price", max_waiting_time=0.0, deadline_s=0.0,
                max_budget=0.0, auction_id="", reputation=None, weights=None):
    """Entry point used by the live orchestrator (server.py)."""
    return determine_winner(bids, method="auction", mode=mode,
                            max_waiting_time=max_waiting_time,
                            deadline_s=deadline_s, max_budget=max_budget,
                            auction_id=auction_id, reputation=reputation,
                            weights=weights)


# ──────────────────────────── L1: internal consistency (T17) ────────────────────────────

def _rel_err(a, b):
    return abs(a - b) / max(abs(b), 1e-12)


def verify_bid_consistency(bid, cfg=None):
    """L1: recompute the find_price chain from the bid's own declared fields.

    Pure arithmetic — an inconsistent bid is rejected (paper §6.3 layer 1).
    Returns (ok, reasons).
    """
    cfg = cfg or load_config()
    eps = cfg["validation"]["l1_rel_eps"]
    reasons = []
    t_h = bid.expected_time / 3600.0

    checks = [
        ("it_energy_kwh", bid.it_energy_kwh, bid.expected_kW * t_h),
        ("facility_energy_kwh", bid.facility_energy_kwh, bid.it_energy_kwh * bid.pue),
        ("price", bid.price, bid.facility_energy_kwh * bid.electricity_price_per_kwh),
        ("operational_co2_g", bid.operational_co2_g,
         bid.facility_energy_kwh * bid.grid_intensity_gco2_per_kwh),
        ("embodied_co2_g", bid.embodied_co2_g,
         bid.embodied_kg_total * 1000.0
         / refdata.HARDWARE_LIFETIME_HOURS / refdata.HARDWARE_UTILIZATION * t_h),
        ("total_co2_g", bid.total_co2_g, bid.operational_co2_g + bid.embodied_co2_g),
    ]
    for name, declared, recomputed in checks:
        if _rel_err(declared, recomputed) > eps:
            reasons.append(
                f"L1 {name}: declared {declared:.6g} vs recomputed {recomputed:.6g}")
    return (not reasons), reasons


# ──────────────────────────── L2: reference plausibility (T17) ────────────────────────────

def verify_bid_plausibility(bid, client_cpu, client_time, cfg=None, score_lookup=None):
    """L2: validate declared INPUTS against the versioned reference oracle.

    Exact-lookup mismatch on a constant rejects (no honest reason to differ
    from the shared tables in v1). The runtime check uses the ±time_band; the
    power band and an unavailable score only FLAG (paper: audit, not reject).
    Returns (ok, reasons, flags).
    """
    cfg = cfg or load_config()
    v = cfg["validation"]
    tol = v["lookup_rel_eps"]
    reasons, flags = [], []

    lookups = [
        ("electricity_price_per_kwh", bid.electricity_price_per_kwh,
         refdata.find_kWH(bid.location)),
        ("pue", bid.pue, refdata.PUE_MAP.get(bid.location, refdata.DEFAULT_PUE)),
        ("grid_intensity_gco2_per_kwh", bid.grid_intensity_gco2_per_kwh,
         refdata.GRID_INTENSITY_GCO2_PER_KWH.get(bid.location,
                                                 refdata.DEFAULT_GRID_INTENSITY)),
        ("embodied_kg_total", bid.embodied_kg_total,
         refdata.CPU_EMBODIED_KGCO2.get(bid.cpu_model,
                                        refdata.DEFAULT_EMBODIED_KGCO2)),
    ]
    for name, declared, expected in lookups:
        if _rel_err(declared, expected) > tol:
            reasons.append(
                f"L2 {name}: declared {declared:.6g} but reference "
                f"[{refdata.REFERENCE_VERSION}] says {expected:.6g}")

    score_lookup = score_lookup or refdata.cpu_score
    score_client = score_lookup(client_cpu) if client_cpu else None
    score_node = score_lookup(bid.cpu_model)
    if client_time and score_client and score_node:
        expected_time = float(client_time) * score_client / score_node
        if _rel_err(bid.expected_time, expected_time) > v["time_band"]:
            reasons.append(
                f"L2 expected_time: declared {bid.expected_time:.6g}s but "
                f"score scaling gives {expected_time:.6g}s (band ±{v['time_band']:.0%})")
    else:
        flags.append(f"score_unavailable:{client_cpu!r}/{bid.cpu_model!r}")

    lo_kw, hi_kw = v["power_band_kw"]
    if not (lo_kw <= bid.expected_kW <= hi_kw):
        flags.append(f"power_out_of_band:{bid.expected_kW:.4g}kW")

    return (not reasons), reasons, flags


def flag_price_outliers(bids, cfg=None):
    """Population check: flag suspiciously LOW prices by robust MAD z-score
    in LOG space — prices are multiplicative (heterogeneous fleets span
    orders of magnitude), so linear MAD would never flag a near-zero quote.

    Flagged bids are not rejected — they get tighter scrutiny at settlement
    (paper: extreme outliers are audited, not equated with dishonesty).
    """
    cfg = cfg or load_config()
    z_bar = cfg["validation"]["outlier_mad_z"]
    if len(bids) < 4:
        return set()
    flagged = {b.server.address for b in bids if b.price <= 0}
    logs = [math.log(b.price) for b in bids if b.price > 0]
    if len(logs) < 4:
        return flagged
    med = statistics.median(logs)
    mad = statistics.median([abs(x - med) for x in logs])
    if mad <= 0:
        return flagged
    for b in bids:
        if b.price <= 0:
            continue
        z = (med - math.log(b.price)) / (1.4826 * mad)  # low side: under-quoting
        if z > z_bar:
            flagged.add(b.server.address)
    return flagged


# ──────────────────────────── L3: reconciliation + penalties (T18) ────────────────────────────

def reconcile(bid, report, final_price, cfg=None):
    """Post-execution reconciliation of realized outcome vs the winning bid.

    Primary deviation is cost (energy-derived); when no trusted energy counter
    is available the settlement falls back to the time deviation and is marked
    energy-unverified — never silently presented as measured (paper §6.4).

    Escrow semantics: the client escrowed `final_price`. On honesty the node
    receives it all. On material positive deviation the node receives at most
    its own bid (never rewarded for under-quoting), the remainder of the
    escrow returns to the client, and the node is additionally slashed
    min(k·(δ−τ)·bid, cap) from its stake, routed client-first then treasury.
    Returns a settlement dict.
    """
    cfg = cfg or load_config()
    s = cfg["settlement"]
    tau, k = s["tau"], s["k"]
    cap = s["slash_cap_x_bid"] * bid.price

    if report is None or report.exit_code != 0:
        return settle_non_delivery(bid, final_price, cfg)

    delta_time = ((report.exec_duration_s - bid.expected_time)
                  / max(bid.expected_time, 1e-9))
    energy_verified = bool(report.energy_available)
    if energy_verified:
        realized_facility_kwh = report.rapl_energy_kwh * bid.pue
        realized_price = realized_facility_kwh * bid.electricity_price_per_kwh
        delta_cost = (realized_price - bid.price) / max(bid.price, 1e-12)
        delta = delta_cost
    else:
        realized_price = None
        delta_cost = 0.0
        delta = delta_time

    if delta <= tau:
        return {
            "state": "SETTLED_HONEST",
            "pay_node": final_price,
            "refund_client": 0.0,
            "slash": 0.0,
            "treasury": 0.0,
            "delta_cost": delta_cost,
            "delta_time": delta_time,
            "abs_delta": abs(delta),
            "energy_verified": energy_verified,
            "realized_price": realized_price,
        }

    pay_node = min(final_price, bid.price)
    escrow_back = final_price - pay_node
    slash = min(k * (delta - tau) * bid.price, cap)
    overage = (max(realized_price - bid.price, 0.0) if energy_verified
               else (delta - tau) * bid.price)
    compensate = min(slash, overage)
    return {
        "state": "SETTLED_PENALIZED",
        "pay_node": pay_node,
        "refund_client": escrow_back + compensate,
        "slash": slash,
        "treasury": slash - compensate,
        "delta_cost": delta_cost,
        "delta_time": delta_time,
        "abs_delta": abs(delta),
        "energy_verified": energy_verified,
        "realized_price": realized_price,
    }


def settle_non_delivery(bid, final_price, cfg=None):
    """Non-delivery (no report in time, or exit_code != 0): full refund of the
    escrow to the client and the maximum slash from the node's stake."""
    cfg = cfg or load_config()
    cap = cfg["settlement"]["slash_cap_x_bid"] * bid.price
    return {
        "state": "REFUNDED_SLASHED",
        "pay_node": 0.0,
        "refund_client": final_price,
        "slash": cap,
        "treasury": cap,
        "delta_cost": 0.0,
        "delta_time": 0.0,
        "abs_delta": cfg["reputation"]["nondelivery_delta"],
        "energy_verified": False,
        "realized_price": None,
    }


# ──────────────────────────── reputation (T18) ────────────────────────────

def update_reputation(prev, abs_delta, cfg=None):
    """EWMA of |deviation|; lower is better. Non-delivery counts as
    nondelivery_delta (1.0)."""
    cfg = cfg or load_config()
    alpha = cfg["reputation"]["alpha"]
    return (1.0 - alpha) * prev + alpha * abs_delta


def decay_reputation(prev, cfg=None):
    """Per-auction-round decay toward the neutral init value, so barred nodes
    eventually re-qualify (recovery path)."""
    cfg = cfg or load_config()
    r = cfg["reputation"]
    return r["init"] + (prev - r["init"]) * r["decay"]


def reputation_eligible(rep_value, cfg=None):
    """Eligibility gate: barred while EWMA |deviation| exceeds bar_x_tau · τ."""
    cfg = cfg or load_config()
    return rep_value <= cfg["reputation"]["bar_x_tau"] * cfg["settlement"]["tau"]


def required_stake(rep_value, cfg=None):
    """Stake requirement; probation band (τ < rep ≤ 2τ) needs a multiple."""
    cfg = cfg or load_config()
    stake = cfg["settlement"]["stake"]
    if rep_value > cfg["settlement"]["tau"]:
        return stake * cfg["reputation"]["probation_stake_x"]
    return stake


def read_route_guide_database():
    """Reads the route guide database.

    Returns:
      The full contents of the route guide database as a sequence of
        route_guide_pb2.Features.
    """
    feature_list = []
    with open("test_db.json") as route_guide_db_file:
        for item in json.load(route_guide_db_file):
            feature = test_pb2.Transaction(
                senderAddr=test_pb2.WalletAddr(
                    addr=item["walletAddr"]
                ),
                recepientAddr=test_pb2.WalletAddr(
                    addr=item["transaction"]["receipient"]
                ),
                amount=item["transaction"]["amount"]
            )
            feature_list.append(feature)
    return feature_list
