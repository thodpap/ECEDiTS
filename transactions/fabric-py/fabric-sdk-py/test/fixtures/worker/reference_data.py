"""Authoritative reference tables for bid construction and validation (T12).

Single source of truth: the worker's find_price.py imports these tables to
construct bids, and the orchestrator loads this same module (api/reference_data.py)
as its Layer-2 validation oracle — so a bid built honestly from these tables
always reproduces exactly under validation.

Every table is a STATIC SNAPSHOT with recorded provenance. There is no temporal
resolution: PUE, electricity price, and grid carbon intensity are annual/typical
values at city-level geography. The paper reports this explicitly (§5.4,
threats to validity): these are not live measurements.
"""

import hashlib
import json

# Bump when any table below changes; stamped into validation verdicts and
# run records so every bid/settlement is traceable to the exact reference set.
REFERENCE_VERSION = "2026.07-r1"


# ── Electricity price (USD/kWh) ──────────────────────────────────────────────
# Static snapshot of typical grid retail prices per city, assembled July 2025
# from public tariff aggregates (GlobalPetrolPrices-style summaries). Rounded
# to 2 decimals; not live and not contract-specific.
ELECTRICITY_PRICE_PER_KWH = {
    "New York": 0.21,
    "Berlin": 0.35,
    "Tokyo": 0.28,
    "Mumbai": 0.10,
    "São Paulo": 0.15,
    "London": 0.30,
    "Sydney": 0.25,
    "Toronto": 0.18,
    "Cape Town": 0.14,
    "Paris": 0.32,
}
DEFAULT_ELECTRICITY_PRICE = 0.20  # global rough average, same snapshot


def find_kWH(location: str):
    """Electricity price for `location`, falling back to the global default."""
    return ELECTRICITY_PRICE_PER_KWH.get(location, DEFAULT_ELECTRICITY_PRICE)


# ── Power Usage Effectiveness (facility_kWh / IT_kWh) ────────────────────────
# Typical operator-reported figures per metro region. The default is the
# Uptime Institute Global Data Center Survey global average (2023 edition,
# annual average PUE = 1.58).
PUE_MAP = {
    "New York": 1.58,
    "Berlin": 1.50,
    "Tokyo": 1.65,
    "Mumbai": 1.80,
    "São Paulo": 1.75,
    "London": 1.45,
    "Sydney": 1.55,
    "Toronto": 1.40,
    "Cape Town": 1.85,
    "Paris": 1.45,
}
DEFAULT_PUE = 1.58


# ── Grid carbon intensity (gCO2eq/kWh, location-based, annual average) ───────
# Sources: ElectricityMaps yearly summaries, IEA country factors, ENTSO-E (EU),
# EPA eGRID (US), 2023–2024 vintages. Location-based accounting (grid average),
# NOT market-based. The default is the IEA global average (~475 gCO2eq/kWh).
GRID_INTENSITY_GCO2_PER_KWH = {
    "New York": 250.0,
    "Berlin": 380.0,
    "Tokyo": 480.0,
    "Mumbai": 700.0,
    "São Paulo": 100.0,
    "London": 220.0,
    "Sydney": 510.0,
    "Toronto": 30.0,
    "Cape Town": 900.0,
    "Paris": 55.0,
}
DEFAULT_GRID_INTENSITY = 475.0


# ── Embodied CO2eq per CPU package (kg) ──────────────────────────────────────
# Approximated from Boavizta impact datasets and vendor LCA/PCF reports
# (Apple product environmental reports, Dell/HP carbon footprint sheets).
# CPU package only — whole-machine embodied carbon is 3–5x higher and split
# across DRAM/SSD/board/PSU/chassis. Values are order-of-magnitude estimates,
# reported separately from ranking (T13).
CPU_EMBODIED_KGCO2 = {
    "Apple M2 Max 12 Core 3680 MHz": 30.0,
    "AMD Turion II N550 Dual-Core": 18.0,
    "12th Gen Intel Core i7-12650H": 22.0,
    "AMD Ryzen 9 7950X": 30.0,
    "Intel Xeon Platinum 8380": 70.0,
    "AMD EPYC 7763": 80.0,
    "Apple M1 8 Core": 20.0,
    "Intel Core i5-13600K": 24.0,
    "Raspberry Pi 4 BCM2711": 5.0,
    "AMD Ryzen 5 5600X": 22.0,
}
DEFAULT_EMBODIED_KGCO2 = 23.0

# SCI-style allocation assumptions (Green Software Foundation SCI v1.1):
# amortize the package footprint over a 4-year service life at 50% average
# utilisation. Both are calibration parameters; embodied_sensitivity.py sweeps
# them (T13).
HARDWARE_LIFETIME_HOURS = 4 * 365 * 24  # 35040 h
HARDWARE_UTILIZATION = 0.5


def tables_hash() -> str:
    """Content hash of every reference table, for validation provenance."""
    payload = json.dumps(
        {
            "version": REFERENCE_VERSION,
            "electricity": ELECTRICITY_PRICE_PER_KWH,
            "default_electricity": DEFAULT_ELECTRICITY_PRICE,
            "pue": PUE_MAP,
            "default_pue": DEFAULT_PUE,
            "grid": GRID_INTENSITY_GCO2_PER_KWH,
            "default_grid": DEFAULT_GRID_INTENSITY,
            "embodied": CPU_EMBODIED_KGCO2,
            "default_embodied": DEFAULT_EMBODIED_KGCO2,
            "lifetime_h": HARDWARE_LIFETIME_HOURS,
            "utilization": HARDWARE_UTILIZATION,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
