"""Orchestrator-side access to the shared reference tables (L2 oracle, T17).

Loads test/fixtures/worker/reference_data.py by path so the validation oracle
and the workers' bid construction are literally the same module — no torch,
OpenAI, or docker imports come along with it. Also provides the cache-only
CPU-score lookup: the orchestrator never calls the LLM extractor; a CPU model
missing from the committed cache yields None and the runtime-scaling check is
skipped with a flag rather than guessed.
"""

import importlib.util
import json
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_WORKER_DIR = _HERE.parent / "test" / "fixtures" / "worker"
_REF_PATH = _WORKER_DIR / "reference_data.py"
_SCORES_PATH = _WORKER_DIR / "cpu_scores_cache.json"

_spec = importlib.util.spec_from_file_location("worker_reference_data", _REF_PATH)
_ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ref)

REFERENCE_VERSION = _ref.REFERENCE_VERSION
ELECTRICITY_PRICE_PER_KWH = _ref.ELECTRICITY_PRICE_PER_KWH
DEFAULT_ELECTRICITY_PRICE = _ref.DEFAULT_ELECTRICITY_PRICE
find_kWH = _ref.find_kWH
PUE_MAP = _ref.PUE_MAP
DEFAULT_PUE = _ref.DEFAULT_PUE
GRID_INTENSITY_GCO2_PER_KWH = _ref.GRID_INTENSITY_GCO2_PER_KWH
DEFAULT_GRID_INTENSITY = _ref.DEFAULT_GRID_INTENSITY
CPU_EMBODIED_KGCO2 = _ref.CPU_EMBODIED_KGCO2
DEFAULT_EMBODIED_KGCO2 = _ref.DEFAULT_EMBODIED_KGCO2
HARDWARE_LIFETIME_HOURS = _ref.HARDWARE_LIFETIME_HOURS
HARDWARE_UTILIZATION = _ref.HARDWARE_UTILIZATION
tables_hash = _ref.tables_hash

_scores_cache = None


def cpu_score(cpu_model: str):
    """Benchmark score from the committed cache, or None if unknown."""
    global _scores_cache
    if _scores_cache is None:
        try:
            _scores_cache = json.loads(_SCORES_PATH.read_text())
        except OSError:
            _scores_cache = {}
    return _scores_cache.get(cpu_model)
