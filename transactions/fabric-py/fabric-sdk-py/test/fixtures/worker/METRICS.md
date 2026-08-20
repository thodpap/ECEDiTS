# Energy & Carbon Metrics — Implementation & Methodology

Two artefacts per workload run: an **operational cost** estimate (USD) and a
**total carbon** estimate (gCO₂eq, operational + embodied), accompanied by
the full set of intermediate variables required to reconstruct them.

---

## 1. Cost model

```
IT_energy_kWh    = predicted_power_kW × execution_time_h
facility_kWh     = IT_energy_kWh × PUE
total_price [$]  = facility_kWh × electricity_price_$/kWh
```

| Variable             | Source                                               | Notes                                                  |
| -------------------- | ---------------------------------------------------- | ------------------------------------------------------ |
| `predicted_power_kW` | `predict_power()` MLP (or RAPL when available)       | Watts → kW                                             |
| `execution_time_h`   | `client_time × score(client)/score(self) / 3600`     | seconds → hours (**unit fix vs. prior code**)          |
| `PUE`                | `PUE_MAP[location]`                                  | default 1.58 (Uptime Institute global average)         |
| `electricity_price`  | `find_kWH[location]`                                 | $/kWh                                                  |

## 2. Carbon model

```
operational_CO₂_g = facility_kWh × grid_intensity_gCO₂/kWh
embodied_CO₂_g    = (embodied_kg × 1000 / lifetime_h / utilization) × execution_time_h
total_CO₂_g       = operational_CO₂_g + embodied_CO₂_g
```

| Variable          | Source                                  | Default                                |
| ----------------- | --------------------------------------- | -------------------------------------- |
| `grid_intensity`  | `GRID_INTENSITY_GCO2_PER_KWH[location]` | 475 g/kWh (IEA global)                 |
| `embodied_kg`     | `CPU_EMBODIED_KGCO2[cpu_model]`         | 23 kg (Boavizta-derived)               |
| `lifetime_h`      | constant                                | 4 years × 8760 h = 35 040 h            |
| `utilization`     | constant                                | 0.5 (Cloud Carbon Footprint / GA)      |

## 3. Per-run telemetry (`run_records.jsonl`)

| Field                                                                              | Provenance                                                  |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `image_pull.{bytes_downloaded, image_size_bytes, duration_s}`                      | low-level `docker.api.pull` stream                          |
| `idle_power_W`, `idle_cpu_pct`                                                     | 5 s pre-run RAPL + `psutil`                                 |
| `cpu_freq_{start,end}_mhz` and per-sample frequency                                | `psutil.cpu_freq()`                                         |
| `rapl_energy_J`, `rapl_energy_kwh`                                                 | `/sys/class/powercap/{intel,amd}-rapl:*/energy_uj`          |
| `marginal_energy_kwh = rapl_kwh − idle_W × duration / 3.6e6`                       | derived                                                     |
| `container.{cpu_total_ns, online_cpus, mem_peak/avg, blkio_*, net_*}`              | `container.stats(stream=False)` polled at 1 Hz              |
| `host_cpu_freq_{min,avg,max}`, `host_cpu_pct_avg`                                  | per-sample `psutil`                                         |
| `estimate.{...}`                                                                   | full `find_price()` dict (model inputs and outputs)         |
| `exec_duration_s`, `exit_code`, `ts_utc`, `host`, `cpu_model`, `location`, `image` | run identifiers                                             |

---

## 4. Why this is enough for the paper

1. **GHG-Protocol-complete.** Operational covers Scope 2 (purchased
   electricity, PUE-corrected to facility level); embodied covers Scope 3
   (manufacturing) amortised over hardware lifetime. Reporting only one is
   the most common error in CS-energy literature — we report both.

2. **Marginal energy, not just total.** The 5 s idle baseline lets us
   subtract floor power and report the energy *attributable to the workload*.
   This is the comparable quantity required by Green Algorithms (Lannelongue
   et al., 2021) and Cloud Carbon Footprint to compare across heterogeneous
   hardware.

3. **Container-scoped attribution.** `container.stats` measures the workload
   container, not the worker process or host. Without this, an idle worker
   would mask the workload's own usage. Same approach as Kepler / Scaphandre.

4. **Measure first, predict only as fallback.** RAPL is the standard
   reference for CPU + DRAM energy on Linux/x86 (Intel SDM Vol. 3B §15.10).
   When RAPL is unavailable (macOS, AMD without `amd_energy`, container
   without `/sys/class/powercap` mounted), the MLP estimate is reported
   instead — and the record makes the path explicit (`rapl_energy_J = null`),
   so a reviewer can filter measured-only runs.

5. **DVFS observed, not assumed.** Per-second CPU frequency sampling
   distinguishes "10 s at 3.6 GHz" from "20 s at 1.2 GHz" — same wall time at
   ~100 % utilisation, very different energy. Most papers in this area do
   not capture this.

6. **Lifecycle costs are accounted, not buried.** Image-pull compressed
   bytes and duration are tracked separately from execution, so network
   energy and setup overhead are distinguishable from compute.

7. **Reproducibility.** Each run appends one self-contained JSON line to
   `run_records.jsonl` with timestamps, host, CPU model, location, and every
   intermediate. The paper's dataset *is* this file; nothing is computed at
   write-time that cannot be re-derived from the stored fields.

8. **Defaults are sourced and swappable.** PUE, grid intensity, and
   embodied-carbon maps use documented defaults (Uptime Institute, IEA,
   Boavizta). Each is keyed by location/CPU and falls back to a stated global
   average. Replacing them with the ElectricityMaps or Boavizta APIs is a
   one-function change.

---

## 5. Limitations (declare explicitly in the paper)

- **Annual-average grid intensity.** Hourly variation reaches 5× in
  renewable-heavy grids; static yearly figures bound but do not capture
  time-of-use carbon. → future work: ElectricityMaps real-time API.
- **CPU-only embodied carbon.** DRAM/SSD/board/PSU/chassis are folded into
  the bulk default. → future work: Boavizta full-machine LCA per node.
- **Static PUE per location.** Real PUE varies seasonally; the values are
  operator-typical. Acceptable for relative cross-location comparisons.
- **Single-tenant attribution.** No per-process RAPL split (Kepler-style
  eBPF) — single-workload-per-node assumption.
- **No refrigerant GWP, no WUE.** Standard omission in this class of work;
  flagged in the limitations section of the paper.
- **Apple Silicon nodes** have no RAPL; only the MLP estimate is available.
  `powermetrics` would close this gap but requires `sudo`.

---

## 6. References

- Lannelongue, Grealey, Inouye (2021), *Green Algorithms: Quantifying the
  Carbon Footprint of Computation*, Advanced Science 8(12).
- Boavizta, *Datavizta methodology and embodied-carbon database*.
- Cloud Carbon Footprint, ThoughtWorks — open methodology.
- Uptime Institute, *Global Data Center Survey* — PUE benchmarks.
- IEA, *Electricity 2024* — annual grid carbon intensity.
- GHG Protocol — Scope 2 and Scope 3 definitions.
- Intel SDM Vol. 3B §15.10 — RAPL counter semantics.
