"""Embodied-carbon sensitivity analysis (T13).

The embodied term (paper Eq. 19) divides a CPU-package manufacturing footprint
by an assumed service lifetime and average utilisation. Both are calibration
assumptions, not measurements — this script quantifies exactly how much the
reported embodied share of total CO2 moves across plausible assumption ranges
(lifetime 3–5 years × utilisation 0.3–0.7), over the committed 50-node bid
fixture. This is the evidence behind two paper decisions:

  1. embodied emissions are REPORTED but never enter the allocation score;
  2. the frozen defaults (4 years, 0.5) sit mid-range.

Run:  venv/bin/python api/embodied_sensitivity.py
Writes api/embodied_sensitivity_results.json.
"""

import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "test/fixtures/worker/bids_fixture.json"
OUT = HERE / "embodied_sensitivity_results.json"

LIFETIME_YEARS = [3, 4, 5]
UTILISATIONS = [0.3, 0.5, 0.7]


def embodied_g(embodied_kg, lifetime_h, utilisation, exec_time_h):
    return embodied_kg * 1000.0 / lifetime_h / utilisation * exec_time_h


def main():
    fixture = json.loads(FIXTURE.read_text())
    bids = list(fixture["bids"].values())

    grid = []
    for years in LIFETIME_YEARS:
        for util in UTILISATIONS:
            lifetime_h = years * 365 * 24
            shares = []
            for b in bids:
                t_h = b["execution_time_s"] / 3600.0
                emb = embodied_g(b["embodied_kg_total"], lifetime_h, util, t_h)
                total = b["operational_co2_g"] + emb
                shares.append(emb / total if total > 0 else 0.0)
            grid.append({
                "lifetime_years": years,
                "utilisation": util,
                "embodied_share_mean": round(mean(shares), 4),
                "embodied_share_min": round(min(shares), 4),
                "embodied_share_max": round(max(shares), 4),
            })

    default = next(g for g in grid
                   if g["lifetime_years"] == 4 and g["utilisation"] == 0.5)
    spread = (max(g["embodied_share_mean"] for g in grid)
              / max(min(g["embodied_share_mean"] for g in grid), 1e-9))

    result = {
        "fixture": str(FIXTURE.name),
        "n_bids": len(bids),
        "grid": grid,
        "frozen_default": default,
        "mean_share_spread_across_assumptions": round(spread, 2),
        "note": ("Embodied share of total CO2 varies by this factor across "
                 "plausible lifetime/utilisation assumptions alone, which is "
                 "why the embodied term is reported separately and excluded "
                 "from the allocation score."),
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")

    print(f"{'lifetime':>9} {'util':>5} {'mean share':>11} {'min':>7} {'max':>7}")
    for g in grid:
        tag = "  <- frozen default" if g is default else ""
        print(f"{g['lifetime_years']:>7}y {g['utilisation']:>5} "
              f"{g['embodied_share_mean']:>10.2%} {g['embodied_share_min']:>7.2%} "
              f"{g['embodied_share_max']:>7.2%}{tag}")
    print(f"\nMean embodied share varies {spread:.1f}x across the assumption grid.")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
