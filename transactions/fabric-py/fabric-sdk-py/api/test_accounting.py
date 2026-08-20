"""Unit tests for the accounting chain, validation, allocator, and settlement.

T12 asks for unit/arithmetic tests of the energy/cost/carbon chain; the same
suite doubles as the regression harness for the L1 validator (which recomputes
the identical chain), the T15/T16 frozen allocation policy, and the T18
settlement arithmetic.

Run:  venv/bin/python -m pytest api/test_accounting.py -q
"""

import json
import math
from pathlib import Path

import pytest

import reference_data as refdata
import resources1 as R
import test_pb2

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "test/fixtures/worker/bids_fixture.json"


# ──────────────────────────── helpers ────────────────────────────

def make_honest_bid(ip="10.0.0.1", cpu="AMD Ryzen 9 7950X", location="Toronto",
                    expected_time=350.0, expected_kW=0.57):
    """Build a bid the way find_price does, from the shared reference tables."""
    pue = refdata.PUE_MAP.get(location, refdata.DEFAULT_PUE)
    grid = refdata.GRID_INTENSITY_GCO2_PER_KWH.get(location,
                                                   refdata.DEFAULT_GRID_INTENSITY)
    elec = refdata.find_kWH(location)
    embodied_kg = refdata.CPU_EMBODIED_KGCO2.get(cpu, refdata.DEFAULT_EMBODIED_KGCO2)

    t_h = expected_time / 3600.0
    it = expected_kW * t_h
    fac = it * pue
    price = fac * elec
    op = fac * grid
    emb = embodied_kg * 1000.0 / refdata.HARDWARE_LIFETIME_HOURS \
        / refdata.HARDWARE_UTILIZATION * t_h
    return test_pb2.Bid(
        price=price, expected_kW=expected_kW, expected_time=expected_time,
        server=test_pb2.IpAddr(address=ip), workload_id="w", cpu_model=cpu,
        location=location, total_co2_g=op + emb, operational_co2_g=op,
        embodied_co2_g=emb, pue=pue, grid_intensity_gco2_per_kwh=grid,
        it_energy_kwh=it, facility_energy_kwh=fac,
        electricity_price_per_kwh=elec, embodied_kg_total=embodied_kg,
        image_cached=True)


# ──────────────────────────── accounting chain (T12) ────────────────────────────

def test_it_energy_kwh_hand_computed():
    # 0.5 kW for 7200 s = 1.0 kWh
    assert 0.5 * (7200 / 3600.0) == pytest.approx(1.0)


def test_full_chain_hand_computed():
    # Paper Eqs. 20–22 with round numbers: P=0.5 kW, T=3600 s, PUE=1.5,
    # π=0.30 $/kWh, CI=200 g/kWh → IT=0.5, fac=0.75, cost=0.225, CO2=150 g.
    it = 0.5 * (3600 / 3600.0)
    fac = it * 1.5
    assert fac == pytest.approx(0.75)
    assert fac * 0.30 == pytest.approx(0.225)
    assert fac * 200.0 == pytest.approx(150.0)


def test_embodied_formula_hand_computed():
    # Paper Eq. 19: 35.04 kg over 35040 h at 0.5 utilisation, 1 h job →
    # 35.04*1000/35040/0.5 * 1 = 2.0 g
    emb = 35.04 * 1000.0 / refdata.HARDWARE_LIFETIME_HOURS \
        / refdata.HARDWARE_UTILIZATION * 1.0
    assert refdata.HARDWARE_LIFETIME_HOURS == 35040
    assert emb == pytest.approx(2.0)


def test_reference_tables_have_provenance_version():
    assert refdata.REFERENCE_VERSION
    assert len(refdata.tables_hash()) == 16


def test_find_price_imports_shared_tables():
    # Guard against re-inlining the tables in find_price.py: worker and
    # orchestrator must keep reading the same module (T12 single source).
    src = (HERE.parent / "test/fixtures/worker/find_price.py").read_text()
    assert "from reference_data import" in src


# ──────────────────────────── L1/L2 validation (T17) ────────────────────────────

def test_honest_bid_passes_both_layers():
    bid = make_honest_bid()
    ok1, reasons1 = R.verify_bid_consistency(bid)
    assert ok1, reasons1
    ok2, reasons2, _ = R.verify_bid_plausibility(bid, None, None)
    assert ok2, reasons2


def test_l1_catches_each_corrupted_field():
    for field in ("price", "it_energy_kwh", "facility_energy_kwh",
                  "operational_co2_g", "embodied_co2_g", "total_co2_g"):
        bid = make_honest_bid()
        setattr(bid, field, getattr(bid, field) * 0.5)
        ok, reasons = R.verify_bid_consistency(bid)
        assert not ok and any(field in r for r in reasons), field


def test_l2_catches_constant_and_runtime_lies():
    bid = make_honest_bid()
    bid.pue = 1.01
    ok, reasons, _ = R.verify_bid_plausibility(bid, None, None)
    assert not ok and any("pue" in r for r in reasons)

    # Runtime lie: with the committed score cache, i7 → Ryzen 9 scaling of a
    # 1000 s reference is ~350 s; claiming half of that must reject.
    bid2 = make_honest_bid(expected_time=175.0)
    ok2, reasons2, _ = R.verify_bid_plausibility(
        bid2, "12th Gen Intel Core i7-12650H", "1000")
    assert not ok2 and any("expected_time" in r for r in reasons2)


def test_l2_unknown_cpu_flags_not_rejects():
    bid = make_honest_bid(cpu="Mystery CPU 9000")
    ok, _, flags = R.verify_bid_plausibility(bid, "Also Unknown", "1000")
    assert ok
    assert any("score_unavailable" in f for f in flags)


def test_fixture_population_passes_and_outlier_flagged():
    fixture = json.loads(FIXTURE.read_text())
    bids = []
    for ip, e in fixture["bids"].items():
        bids.append(test_pb2.Bid(price=e["total_price"],
                                 server=test_pb2.IpAddr(address=ip)))
    assert R.flag_price_outliers(bids) == set()
    low = test_pb2.Bid(price=1e-6, server=test_pb2.IpAddr(address="cheat"))
    assert R.flag_price_outliers(bids + [low]) == {"cheat"}


# ──────────────────────────── allocator (T15/T16) ────────────────────────────

def _bids_with_prices(prices):
    out = []
    for i, p in enumerate(prices):
        b = make_honest_bid(ip=f"10.0.0.{i+1}")
        b.price = p
        out.append(b)
    return out


def test_price_mode_is_reverse_vickrey():
    bids = _bids_with_prices([0.010, 0.013, 0.020])
    res = R.determine_winner_auction(bids, "price", auction_id="a")
    assert res.winner == "10.0.0.1"
    assert res.final_price == pytest.approx(0.013, rel=1e-5)


def test_single_bid_and_wprice_zero_settle_at_own_bid():
    only = make_honest_bid()
    res = R.determine_winner_auction([only], "price", auction_id="a")
    assert res.final_price == pytest.approx(only.price, rel=1e-6)
    bids = _bids_with_prices([0.010, 0.013])
    res2 = R.determine_winner_auction(bids, "time", auction_id="a")  # w_price=0
    assert res2.final_price == pytest.approx(res2.bid_price, rel=1e-6)


def test_critical_price_never_below_own_bid():
    bids = _bids_with_prices([0.010, 0.013, 0.020])
    for mode in ("balanced", "hybrid", "co2", "energy"):
        res = R.determine_winner_auction(bids, mode, auction_id="a")
        assert res.final_price >= res.bid_price - 1e-12, mode


def test_ranking_input_order_independent():
    bids = _bids_with_prices([0.02, 0.013, 0.02, 0.010])
    a = R.determine_winner_auction(bids, "balanced", auction_id="a")
    b = R.determine_winner_auction(list(reversed(bids)), "balanced", auction_id="a")
    assert (a.winner, a.final_price) == (b.winner, b.final_price)


def test_time_mode_prefers_idle_over_busy():
    fast_busy = make_honest_bid(ip="10.0.0.1", expected_time=50.0)
    fast_busy.waiting_time_s = 500.0
    slow_idle = make_honest_bid(ip="10.0.0.2", expected_time=120.0)
    res = R.determine_winner_auction([fast_busy, slow_idle], "time", auction_id="a")
    assert res.winner == "10.0.0.2"


def test_carbon_attribute_is_operational_only():
    # Same operational CO2, wildly different embodied: co2 mode must tie on
    # the operational term, i.e. embodied must not influence ranking (T13).
    a = make_honest_bid(ip="10.0.0.1")
    b = make_honest_bid(ip="10.0.0.2")
    b.embodied_co2_g = a.embodied_co2_g * 1000
    b.total_co2_g = b.operational_co2_g + b.embodied_co2_g
    w = R.PRESET_WEIGHTS["co2"]
    assert R.score_bid(a, w) == pytest.approx(R.score_bid(b, w))


def test_transfer_term():
    cached = make_honest_bid(ip="10.0.0.1")
    uncached = make_honest_bid(ip="10.0.0.2")
    uncached.image_cached = False
    assert R.transfer_time_s(cached) == 0.0
    cfg = R.load_config()
    expect = cfg["transfer"]["default_image_size_bytes"] / (
        cfg["transfer"]["default_bandwidth_mbps"] * 1e6 / 8.0)
    assert R.transfer_time_s(uncached) == pytest.approx(expect)


def test_feasibility_filters():
    bids = _bids_with_prices([0.010, 0.013, 0.020])
    eligible, rejected = R.filter_feasible(bids, max_budget=0.012)
    assert len(eligible) == 1 and rejected["budget"] == 2
    eligible2, rejected2 = R.filter_feasible(bids, deadline_s=10.0)
    assert not eligible2 and rejected2["deadline"] == 3


# ──────────────────────────── settlement (T18) ────────────────────────────

def _report(duration, exit_code=0, energy_kwh=None):
    return test_pb2.ExecutionReport(
        workload_id="w", address="10.0.0.1", exec_duration_s=duration,
        exit_code=exit_code, energy_available=energy_kwh is not None,
        rapl_energy_kwh=energy_kwh or 0.0)


def test_settlement_honest_within_tolerance():
    bid = make_honest_bid()
    d = R.reconcile(bid, _report(bid.expected_time * 1.05), bid.price * 1.2)
    assert d["state"] == "SETTLED_HONEST"
    assert d["pay_node"] == pytest.approx(bid.price * 1.2)
    assert not d["energy_verified"]


def test_settlement_penalized_conserves_money():
    bid = make_honest_bid()
    final_price = bid.price * 1.2
    d = R.reconcile(bid, _report(bid.expected_time * 2.0), final_price)
    assert d["state"] == "SETTLED_PENALIZED"
    assert d["pay_node"] == pytest.approx(bid.price)  # never rewarded above bid
    assert d["slash"] > 0
    outflow = d["pay_node"] + d["refund_client"] + d["treasury"]
    assert outflow == pytest.approx(final_price + d["slash"])


def test_settlement_energy_based_when_available():
    bid = make_honest_bid()
    # Realized IT energy exactly as bid → realized cost == bid price → honest.
    d = R.reconcile(bid, _report(bid.expected_time, energy_kwh=bid.it_energy_kwh),
                    bid.price)
    assert d["energy_verified"] and d["state"] == "SETTLED_HONEST"
    assert d["realized_price"] == pytest.approx(bid.price, rel=1e-5)


def test_settlement_non_delivery():
    bid = make_honest_bid()
    for rep in (None, _report(10.0, exit_code=137)):
        d = R.reconcile(bid, rep, 0.5)
        assert d["state"] == "REFUNDED_SLASHED"
        assert d["refund_client"] == pytest.approx(0.5)
        assert d["pay_node"] == 0.0
        assert d["slash"] == pytest.approx(bid.price)  # cap = 1 x bid


def test_penalty_is_capped():
    bid = make_honest_bid()
    d = R.reconcile(bid, _report(bid.expected_time * 100.0), bid.price)
    cap = R.load_config()["settlement"]["slash_cap_x_bid"] * bid.price
    assert d["slash"] == pytest.approx(cap)


def test_reputation_lifecycle():
    cfg = R.load_config()
    init = cfg["reputation"]["init"]
    assert R.reputation_eligible(init)
    bad = R.update_reputation(init, 1.0)
    for _ in range(3):
        bad = R.update_reputation(bad, 1.0)
    assert not R.reputation_eligible(bad)
    # Recovery: decay converges back toward the neutral init value.
    v = bad
    for _ in range(300):
        v = R.decay_reputation(v)
    assert abs(v - init) < 0.01 and R.reputation_eligible(v)
    # Probation raises the stake requirement.
    assert R.required_stake(init + cfg["settlement"]["tau"]) \
        > R.required_stake(init * 0.5)
