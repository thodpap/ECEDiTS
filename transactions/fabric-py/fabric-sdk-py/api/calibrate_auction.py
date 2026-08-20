"""Calibrate the frozen auction configuration (T16 bounds, T18 τ/stake).

Writes api/auction_config.json, recording HOW every number was derived so the
paper can cite the calibration procedure instead of asserting magic constants:

- Normalization bounds [L_k, U_k] (paper Eq. 4): fixed service-level intervals,
  NOT auction-relative. L_k = 0; U_k = margin × the attribute's maximum over
  the committed 50-node bid fixture (completion additionally allows one queued
  workload of the largest size ahead of the new one). An irrelevant new bidder
  therefore never rescales existing offers.
- Tolerance τ (paper §6.5): the 95th percentile of the positive relative cost
  deviation of an HONEST node whose realized cost is lognormally distributed
  around its bid with σ = honest_sigma. honest_sigma = 0.15 is the same
  honest-noise scale the experiment harness uses (≈ the local power-model
  error class documented in METRICS.md). Computed in closed form:
  τ = exp(z_0.95 · σ) − 1. Physical per-family residuals are not available in
  this repository; real deployments recalibrate from measured honest runs.
- Stake S: 2 × the 95th-percentile fixture bid price — covers the worst-case
  per-job slash (slash_cap = 1 × bid) with headroom.

Run:  venv/bin/python api/calibrate_auction.py
"""

import json
from pathlib import Path
from statistics import NormalDist, quantiles

import reference_data as refdata

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "test/fixtures/worker/bids_fixture.json"
OUT = HERE / "auction_config.json"

BOUND_MARGIN = 1.5
HONEST_SIGMA = 0.15
TAU_PERCENTILE = 0.95
DEFAULT_IMAGE_SIZE_BYTES = 477288177  # pkrimitsas/knapsack-solver:latest, measured pull
DEFAULT_BANDWIDTH_MBPS = 100.0


def p95(values):
    return quantiles(sorted(values), n=20)[-1]  # 19th of 20 cut points = P95


def main():
    fixture = json.loads(FIXTURE.read_text())
    bids = list(fixture["bids"].values())

    exec_times = [b["execution_time_s"] for b in bids]
    energies = [b["facility_energy_kwh"] for b in bids]
    co2s = [b["operational_co2_g"] for b in bids]
    prices = [b["total_price"] for b in bids]

    max_exec = max(exec_times)
    transfer_headroom = DEFAULT_IMAGE_SIZE_BYTES / (DEFAULT_BANDWIDTH_MBPS * 1e6 / 8.0)
    # Completion = waiting + execution + transfer; allow one largest workload
    # queued ahead plus an uncached image pull.
    u_completion = BOUND_MARGIN * (2.0 * max_exec + transfer_headroom)

    tau = round(NormalDist().inv_cdf(TAU_PERCENTILE) * HONEST_SIGMA, 6)
    tau = round(pow(2.718281828459045, NormalDist().inv_cdf(TAU_PERCENTILE) * HONEST_SIGMA) - 1.0, 4)
    stake = round(2.0 * p95(prices), 6)

    config = {
        "reference_version": refdata.REFERENCE_VERSION,
        "reference_tables_hash": refdata.tables_hash(),
        "bounds": {
            "completion_s": [0.0, round(u_completion, 2)],
            "facility_energy_kwh": [0.0, round(BOUND_MARGIN * max(energies), 6)],
            "operational_co2_g": [0.0, round(BOUND_MARGIN * max(co2s), 4)],
            "price": [0.0, round(BOUND_MARGIN * max(prices), 6)],
        },
        "transfer": {
            "default_bandwidth_mbps": DEFAULT_BANDWIDTH_MBPS,
            "default_image_size_bytes": DEFAULT_IMAGE_SIZE_BYTES,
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
            "tau": tau,
            "k": 1.0,
            "slash_cap_x_bid": 1.0,
            "stake": stake,
            "report_deadline_x": 3.0,
        },
        "reputation": {
            "init": tau,
            "alpha": 0.3,
            "bar_x_tau": 2.0,
            "decay": 0.98,
            "probation_stake_x": 2.0,
            "nondelivery_delta": 1.0,
        },
        "confirmation": {"timeout_s": 15.0},
        "calibration": {
            "fixture": str(FIXTURE.relative_to(HERE.parent)),
            "n_fixture_bids": len(bids),
            "bound_rule": f"U = {BOUND_MARGIN} x fixture max "
                          f"(completion: {BOUND_MARGIN} x (2 x max_exec + transfer))",
            "tau_rule": f"p{int(TAU_PERCENTILE*100)} of positive honest cost deviation, "
                        f"lognormal sigma={HONEST_SIGMA}: tau = exp(z*sigma)-1",
            "stake_rule": "2 x p95(fixture bid price)",
        },
    }

    OUT.write_text(json.dumps(config, indent=2) + "\n")
    print(f"tau={tau}  stake={stake}")
    print(f"bounds: {json.dumps(config['bounds'], indent=2)}")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
