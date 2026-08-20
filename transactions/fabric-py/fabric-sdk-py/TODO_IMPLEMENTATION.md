# Paper TODO Implementation Report

**Paper:** `message.txt` — *ECEDiTS: Predictive and Accountable Carbon-Aware
Workload Placement Across Federated Heterogeneous Clusters* (FGCS draft).
**Date:** 2026-07-30.
**Scope rule (agreed):** this repository only implements the TODOs whose
subject lives here — the auction substrate, worker bid construction,
energy/carbon accounting, Fabric settlement, and offline experiments. TODOs
about the physical measurement campaign (8 benchmark workloads × 5 device
classes), the hardware-name resolver, the Qwen static analyzer, and the
PM100/LightGBM study are **owned by co-author artifacts** and are marked *out
of scope* below; nothing about them exists in this codebase (verified by
repo-wide search: zero hits for `prime_search`, `matrix_mul`, `memory_stress`,
`fft_stress`, `amdahl`, `MAPE`, `ministral`, `qwen`, `pm100`, `lightgbm`).

TODO numbering: T1–T38 in order of the 38 `\todo{}` markers in `message.txt`
(T1 = line 104 … T38 = line 1852 of the reviewed revision).

---

## Status at a glance

| TODO | Line | Topic | Status |
|------|------|-------|--------|
| T1  | 104  | Abstract update from reconciled evidence | Out of scope (depends on co-author tables) |
| T2  | 412  | No-reference-runtime policy | **Implemented** |
| T3  | 413  | Mandatory vs target fields + frozen schema | **Implemented** |
| T4  | 652  | Winner confirmation | **Implemented** |
| T5  | 731  | Freeze benchmark source/snapshot | **Partial** (our CPU-score path only) |
| T6  | 740  | 400-item resolver artifact | Out of scope (resolver thesis) |
| T7  | 767  | ρ_HT / thermal-factor equation | Out of scope (not in this codebase) |
| T8  | 798  | Qwen static-analyzer evaluation | Out of scope (analyzer thesis) |
| T9  | 845  | Freeze runtime-model mapping | **Partial** (documented: linear scaling only) |
| T10 | 881  | PM100 feature/split provenance | **Partial** (documented: our path is an MLP) |
| T11 | 913  | Power-bridge code confirmation | **Partial** (documented: no bridge in this repo) |
| T12 | 945  | PUE/carbon/price provenance + tests | **Implemented** |
| T13 | 965  | Embodied source, allocation, sensitivity | **Implemented** |
| T14 | 975  | Q̂, transfer term, fallbacks | **Implemented** |
| T15 | 999  | Freeze implemented auction policy | **Implemented** |
| T16 | 1029 | Score-based allocation + settlement | **Implemented** |
| T17 | 1073 | Pre-auction validation thresholds/auth | **Implemented** |
| T18 | 1168 | τ/k/P_max, state machine, reputation | **Implemented** |
| T19 | 1214 | Implementation freeze + behavior sweep | **Implemented** (documented below) |
| T20 | 1235 | Rebuild measured-hardware table | Out of scope (measurement campaign) |
| T21 | 1287 | p_j provenance | Out of scope (analyzer thesis) |
| T22 | 1294 | Workload parameters/repetitions | Out of scope (measurement campaign) |
| T23 | 1353 | Federation simulation | **Implemented** |
| T24 | 1364 | Noise phase | **Implemented** |
| T25 | 1374 | Strategic phase | **Implemented** |
| T26 | 1384 | Ablations | **Implemented** (simulator-side subset) |
| T27 | 1445 | 40-row telemetry provenance | Out of scope (measurement campaign) |
| T28 | 1500 | Authoritative resolver table | Out of scope (paper-editorial, resolver thesis) |
| T29 | 1567 | Authoritative runtime table | Out of scope (paper-editorial, campaign) |
| T30 | 1577 | Runtime figure | Out of scope (needs campaign raw pairs) |
| T31 | 1620 | GPU power subset provenance | Out of scope (PM100 study) |
| T32 | 1656 | Power figure | Out of scope (needs campaign data) |
| T33 | 1689 | RQ3–RQ5 results | **Implemented** (offline; see §Experiments) |
| T34 | 1795 | Reproducibility package | **Partial** (this repo's inventory below) |
| T35 | 1842 | CRediT statement | Skipped (author decision, not code) |
| T36 | 1845 | Competing-interest declaration | Skipped (author decision, not code) |
| T37 | 1848 | Data/code availability | Skipped (needs DOI/licence decision by authors) |
| T38 | 1852 | Acknowledgements | Skipped (author decision, not code) |

**Totals: 13 implemented, 5 partial (repo-side sliver documented), 4 skipped
(author administrivia), 16 out of repo scope (co-author artifacts).**

---

## Implemented TODOs — what and where

### T15 — Frozen auction policy (paper §6.1)
The prototype is **no longer price-only**. Frozen policy at this revision:
- Modes `price | co2 | time | energy | balanced | hybrid | weighted` are
  preset weight vectors over one multi-attribute score
  (`resources1.PRESET_WEIGHTS`); `price` reduces *exactly* to the original
  reverse Vickrey (unit-tested: `test_price_mode_is_reverse_vickrey`).
- Settlement: critical-price second-score (see T16). Single feasible bid or
  `w_price = 0` ⇒ winner settles at its own bid — a documented limitation; no
  reserve price exists.
- Tie-breaking is fully deterministic: score → earliest completion → best
  reputation (lowest EWMA |deviation|) → `sha256(auction_id|address)`
  (`resources1.rank_bids`). Input-order independence is unit-tested.
- Eligibility before ranking: resource compatibility, one-bid-per-node
  (duplicate rejection), reputation gate, max-waiting-time, deadline, budget.
- The paper's §6.1 should be rewritten from this list (the "price-only
  implemented prototype" narrative in Figs. 6–7 is stale).

### T16 — Weighted allocator + critical-price settlement (paper §6.2)
`resources1.score_bid`: S = w_F·F̃ + w_E·Ẽ + w_C·C̃ + w_b·b̃, lower wins.
Attributes: completion (waiting + runtime + transfer, Eq. 3), **facility**
energy, **operational-only** CO2 (see T13), price. Normalization uses *fixed
service bounds* per Eq. 4 — never auction-relative (the old `hybrid` mode's
auction-relative max normalization is gone). Bounds live in
`api/auction_config.json`, produced by `api/calibrate_auction.py`:
`U = 1.5 × fixture max` per attribute (completion allows one queued largest
job + an uncached pull). Settlement implements Eq. 24: the winner's critical
normalized price derives from the runner-up's score, maps back through the
price bounds, clipped, and never below the winner's own bid
(`determine_winner_weighted`). Reputation does **not** enter the score.
Custom vectors: `auction_mode=weighted` + `w_time/w_energy/w_co2/w_price`
(must sum to 1) on `StartAuction` and `/startAuction`.

### T4 — Winner confirmation (paper §4.3, Alg. 1)
Implemented in the live protocol, not just designed:
- Auction close now selects a **tentative** winner (`AuctionResult.phase =
  awaiting_confirmation`); nothing is paid and the node is not marked busy.
- The tentative winner (discovered via polling `GetAuctionResult`) calls the
  new `ConfirmAward` RPC; `thread_client.submit` does this automatically.
- Confirmation timeout **15 s** (`auction_config.json: confirmation.timeout_s`);
  timeout or explicit decline ⇒ deterministic fallback: failed bidder is
  removed and the remaining pool is re-ranked (critical price recomputed).
  Pool exhaustion ⇒ `phase = unallocated`.
- Reservation lifetime = one confirmation window per candidate; a slot is
  held at most `timeout × remaining candidates`.
- Stake is verified at confirmation (not per-bid — keeps Fabric calls
  single-threaded under the servicer lock), fail-open on ledger errors
  (documented availability-over-enforcement choice).
- Payment (escrow) happens **after** confirmation. All nodes poll until
  `phase ∈ {confirmed, unallocated}` because fallback can promote a loser.
- Simulator mirror: `run_federation_experiment.py` models stale winners
  (`p_stale`) with and without the confirmation/fallback step (T26 ablation).

### T17 — Pre-auction validation (paper §6.3)
`resources1.verify_bid_consistency` (L1) and `verify_bid_plausibility` (L2),
wired into `receiveBid`, with rejection reasons returned to the bidder.
Frozen thresholds (all in `auction_config.json: validation`):

| Tier | Check | Threshold |
|------|-------|-----------|
| Reject | L1 arithmetic chain (6 equations recomputed from the bid's own fields) | rel. error > 1e-3 |
| Reject | L2 exact lookups: electricity price, PUE, grid intensity, embodied kg vs the shared reference tables | rel. tol 1e-4 (float32 transport) |
| Reject | L2 runtime vs score scaling `client_time × S_client/S_node` | outside ±10% |
| Flag | power band | `expected_kW` outside [0.005, 2.0] kW |
| Flag | unknown CPU score | check skipped, flagged, never guessed |
| Audit flag | population outlier | **log-space** MAD z > 3.5, low side (linear MAD cannot flag near-zero quotes in a fleet whose prices span orders of magnitude) |

- Reference versioning: `reference_data.REFERENCE_VERSION` (2026.07-r1) +
  `tables_hash()` stamped into accept messages, auction documents, and
  settlement records.
- The L2 oracle and the workers' bid construction are **the same module**:
  `test/fixtures/worker/reference_data.py`, loaded by the orchestrator via
  `api/reference_data.py`. An honest bid reproduces exactly under validation
  (all 50 fixture bids pass; unit-tested).
- Authentication (frozen v1 stance): one bid per node per auction
  (duplicate/replay rejection), bids bound to `workload_id` (cross-auction
  replay inert), node identity = declared address under the consortium-trust
  assumption of paper §3.4. `Bid.node_pubkey`/`bid_signature` fields exist in
  the schema but are transported unverified — stated future work, no crypto
  theater.
- Orchestrator-side CPU scores come only from the committed
  `cpu_scores_cache.json` — the orchestrator never calls the LLM extractor.

### T18 — Escrow, reconciliation, penalties, reputation (paper §6.4–6.5)
Full pipeline implemented (design: `api/BID_VERIFICATION_AND_PENALTIES.md`,
now realized). Frozen parameters (`auction_config.json`, produced with
recorded derivations by `calibrate_auction.py`):

| Parameter | Frozen value | Derivation |
|-----------|-------------|------------|
| τ (tolerance) | **0.2798** | p95 of positive honest cost deviation, lognormal σ=0.15 (closed form exp(z₀.₉₅σ)−1); σ is the honest-noise scale used throughout the harness. Physical per-family residuals are not in this repo — real deployments recalibrate. |
| k (slope) | 1.0 | design default (swept in T25) |
| P_max (slash cap) | 1.0 × bid price | design default |
| Stake S | 3.017 (USD) | 2 × p95 fixture bid price |
| Report deadline | 3 × expected_time + waiting | design default |
| Reputation | init τ; EWMA α=0.3; non-delivery = 1.0; bar 2τ; decay 0.98/round toward τ; probation stake 2× in (τ, 2τ] | design defaults |

- State machine: BIDDING → (confirm) → **ESCROWED** (client's `final_price`
  moves to the custodian account) → on `SubmitExecutionReport`:
  **SETTLED_HONEST** (δ ≤ τ: full release) / **SETTLED_PENALIZED** (δ > τ:
  node paid ≤ its own bid, escrow remainder + slash-compensation to client,
  `min(k(δ−τ)b, cap)` slashed, residual to treasury) / on deadline expiry or
  `exit_code ≠ 0`: **REFUNDED_SLASHED** (full refund + max slash). Money
  conservation is unit-tested.
- δ basis: energy-derived cost when the report carries RAPL energy;
  otherwise time-based with the settlement marked **energy-unverified**
  (`energy_available=False` — e.g. Apple Silicon workers), never silently
  presented as measured.
- Ledger realization — **Tier A′ (custodian account)**: stock `example_cc`
  cannot create `escrow:<wid>` accounts, so escrow/slash/treasury are
  transfers through the pre-provisioned orchestrator account `10.0.0.0`
  using the existing `invoke`; stake = balance check via `chaincode_query`.
  Tier B (first-class lock/release/slash chaincode) remains future work.
- Ledger units: `LEDGER_SCALE = 1000` (milli-USD). This fixes a latent bug:
  the old code rounded USD amounts to integers, so every real payment
  (≈0.014 USD) had been transferring **zero** on the ledger.
- Reputation gates *eligibility only* (bid rejection + probation stake), and
  is the third tie-break key; it never enters the allocation score.
- Ground truth remains self-reported + plausibility (audit probability 0 in
  v1); random re-execution and attested telemetry are future work — matching
  the paper's honesty about T6-class threats.
- Worker side: `worker.py` builds the report from its run record and submits
  via `/submitExecutionReport`; settlement is returned and printed.

### T2 — No-reference-runtime policy (paper §3.1)
Frozen fallback chain in `StartAuction`:
1. client-supplied (`cpu_name`, `time`) — unchanged;
2. else **historical profile**: median successful settled execution of the
   same workload (settlements collection; realized `exec_duration_s` on the
   executing node's `cpu_model` becomes the reference pair — no new math,
   bidders scale from it as usual);
3. else **reject** the auction with an explicit error.
Profiling runs and conservative upper bounds were considered and not
selected. `/startAuction` now accepts empty `cpu_name`/`time`.

### T3 — Field requirements + frozen schema (paper §3.1/Eq. 1)
`AuctionRequest` gained optional `deadline_s` and `max_budget`; feasibility
filters (Eq. 7 deadline on completion incl. transfer; budget on price) are in
`resources1.filter_feasible`, applied before every strategy, with per-reason
rejection counts persisted in the auction document. Field mapping to Eq. 1:

| Eq. 1 | Meaning | API status |
|-------|---------|-----------|
| I_j | container image | `workload_id` — mandatory |
| T_ref, H_ref | reference runtime/hardware | `time`, `cpu_name` — optional (T2 fallback) |
| w_j | preference weights | `auction_mode` preset or `weighted` + w_* — mandatory (default price) |
| D_j | deadline | `deadline_s` — optional (new) |
| B_max | budget | `max_budget` — optional (new) |
| Γ_j (waiting) | queue constraint | `max_waiting_time` — optional |
| r_j, a_j, m_j, rest of Γ_j | resource class, parallelism, RAM, locality/governance | **target-interface only, absent** — state in the paper |

Frozen schema: `api/test.proto` at this commit (regenerated stubs committed).

### T12 — Accounting input provenance + tests (paper §5.4)
- All reference tables moved to `test/fixtures/worker/reference_data.py`
  with per-table provenance comments: electricity prices = static city-level
  retail snapshot (July 2025 aggregates); PUE default 1.58 = Uptime
  Institute Global Data Center Survey 2023 annual average; grid intensity =
  annual location-based averages (ElectricityMaps/IEA/ENTSO-E/eGRID,
  2023–24 vintages; default 475 = IEA global average); embodied kg =
  Boavizta + vendor LCA approximations (CPU package only). Version string +
  content hash accompany every validation verdict.
- The paper must state: **static snapshots, no temporal resolution,
  city-level geography** for π(t) and CI(t) — the implementation has no live
  feeds.
- Unit/arithmetic tests: `api/test_accounting.py` (24 tests) covers the
  Eq. 19–22 chain hand-computed, L1/L2 behavior, allocator properties, and
  settlement arithmetic. Run: `venv/bin/python -m pytest api/test_accounting.py`.

### T13 — Embodied carbon (paper Eq. 19)
- **Resolved a code/paper contradiction in the paper's favor**: ranking used
  `total_co2_g` (including embodied); the carbon attribute is now
  operational-only in every mode (unit-tested), with embodied still computed,
  reported in bids/records, and excluded from primary ranking.
- Sensitivity analysis: `api/embodied_sensitivity.py` sweeps lifetime
  {3,4,5}y × utilisation {0.3,0.5,0.7} over the 50-bid fixture: mean embodied
  share of total CO2 spans 0.80%–2.94% (**3.7×** across assumptions alone;
  per-bid max 13.7%), which is the quantitative justification for keeping it
  out of the score. Results: `api/embodied_sensitivity_results.json`.
- Allocation rule stated: package footprint amortized over 35,040 h at 0.5
  utilisation (SCI-style), CPU package only — whole-machine is 3–5× higher.

### T14 — Waiting time, transfer term, fallbacks (paper §5.5)
- Q̂ = the centralized waiting-time registry, **stamped by the orchestrator
  and never trusted from the bidder** — the paper should advertise this: the
  queue estimate is not self-reported in this implementation. Fallback: a
  node unknown to the registry is treated as idle (Q̂ = 0), and entries
  lazily expire — both documented limitations.
- Transfer term implemented: workers report `image_cached` (bid-time docker
  lookup) + image size; uncached bids get `size / bandwidth` added to
  completion (default 100 Mbps, default size = the measured knapsack-solver
  image, 477 MB ⇒ 38.2 s) — labeled *modeled, not measured*. Image pull is
  also still logged in run records (measured).
- Input-data transfer: out of scope (self-contained containers) — one line
  in the paper.

### T19 — Implementation freeze + behavior verification (paper §7)
Verified/frozen behaviors at this revision (the §7 rewrite source):
- **Ordering:** StartAuction → 90 s bid window (timer-only finalisation —
  there is **no** early-close on expected-bidder count in this code) →
  waiting-time stamping → feasibility filters → outlier flagging →
  reputation decay → Mongo auction doc → tentative winner →
  confirmation (15 s, fallback chain) → escrow → dispatch (winner runs) →
  execution report (deadline 3×T̂+Q̂) → reconciliation → settlement.
  Payment strictly follows confirmation; settlement strictly follows
  evidence or deadline.
- **Duplicate bids** rejected; **late bids** rejected (auction inactive);
  wrong `workload_id` rejected. Disconnected tentative winners are handled
  by the confirmation timeout; a winner that dies after confirming is
  handled by the non-delivery deadline.
- **Ledger:** milli-USD integer units (`LEDGER_SCALE=1000`), custodian
  account `10.0.0.0`, chaincode `example_cc` v1.0 + v2.x balance upgrades
  (50 bidders × 9000 units), fail-open stake query.
- **Execution log schema:** `run_records.jsonl` (worker) — timestamp, host,
  cpu/location, image + pull bytes/size/duration, exec start/duration, exit
  code, idle baseline, RAPL J/kWh (nullable), marginal energy, container
  stats summary, full estimate snapshot. Settlement records (Mongo
  `settlements`) mirror the reconciliation decision + reference version.
- Repository URL / immutable commit / container digests: to be stamped at
  submission freeze (see T34).

### T23–T26, T33 — Federation experiment suite
`api/run_federation_experiment.py` (offline, drives the *production*
allocator/validator/settlement code; no live stack needed). Configuration
frozen in the results file (`api/federation_experiment_results.json`):
fixture-derived fleets, N ∈ {10, 50, 100}, 300 auctions/run, 60 s arrivals,
warm start (30% busy), σ_true = 0.15, seeds {11,22,33,44,55}, mean ± 95% CI
across seeds. Full numeric results: see §Experiment results below.
Ablation notes: `no static analysis` and `linear-vs-extended runtime` are
prediction-side ablations that belong to the co-author artifacts (this repo
only implements linear scaling); `no reconciliation`/`no reputation` are the
enforcement-off arms of the strategic phase.

---

## Partial TODOs — repo-side slivers

### T5 — Benchmark source freeze (our side only)
Our CPU scores come from a committed PassMark CPU Mark snapshot
(`cpu_list.html`, scraped table) parsed at bid time by an LLM extractor
(`find_cpu_score`, gpt-4.1, temperature 0) with a committed deterministic
cache (`cpu_scores_cache.json`, 10 CPU models — the orchestrator uses the
cache exclusively). Freeze for the paper: source = PassMark CPU Mark,
snapshot = the committed HTML, score field = CPU Mark, cache = committed.
The resolver-benchmark freeze for the 400-item evaluation is the resolver
thesis's to do.

### T9/T10/T11 — What the implemented pipeline actually is
The paper's "implemented prototype" description must be corrected to:
- **Runtime:** linear inverse benchmark-score scaling only
  (`find_price.py`: `T̂ = client_time × S_client / S_node`, Eq. 12). The
  extended-Amdahl model (Eq. 13), capacity-adjusted scores (Eqs. 10–11), and
  thermal factors exist only in the co-author artifact, not in this system.
- **Power:** an **MLP** power predictor (`power_mlp.py`,
  `mlp_power_predictor.pth`) over generic submit-time features
  (`get_system_features`) — *not* LightGBM, and with **no** physical
  idle/TDP bridge (Eqs. 14–18) in the live path. The PM100 LightGBM
  comparison is thesis-side evidence about a different artifact.
- Because the MLP's features don't depend on the node's CPU, L1+L2 can
  reproduce an honest bid exactly (noted in §6.3 of the paper as a property,
  and exploited by the validation design).

### T34 — Reproducibility inventory (this repo's share)
To include in the package at submission freeze: immutable commit hash;
`api/test.proto` (+ regenerated stubs); chaincode `example_cc` version
string; `test/fixtures/worker/reference_data.py` (versioned tables);
`api/auction_config.json` + `api/calibrate_auction.py` (derivations);
fixtures `nodes_50.json`, `bids_fixture.json`, `cpu_scores_cache.json`,
`cpu_list.html`; experiment scripts + results
(`run_federation_experiment.py`, `federation_experiment_results.json`,
`embodied_sensitivity.py` + results, `run_algorithm_experiment.py`,
`run_experiment.py`); tests (`api/test_accounting.py`); design docs
(`api/BID_VERIFICATION_AND_PENALTIES.md`, `api/TIME_MODE_AND_WAITING_TIME.md`,
`test/fixtures/worker/METRICS.md`); exact commands:
`python api/calibrate_auction.py`, `python -m pytest api/test_accounting.py`,
`python api/run_federation_experiment.py`, `python api/embodied_sensitivity.py`.
DOI/licence/repository visibility are author decisions (with T37).

---

## Skipped (author administrivia — no code)
- **T35 CRediT**, **T36 competing interests**, **T37 data availability
  (DOI/licence)**, **T38 acknowledgements**: require decisions/input from
  the author group.

## Out of repo scope (co-author artifacts; flagged to co-authors)
- **T1** abstract numbers (depends on T28/T29 resolution);
- **T6, T8, T21** resolver / Qwen analyzer artifacts and evaluations;
- **T7** capacity-adjusted score constants;
- **T20, T22, T27** measurement-campaign hardware table, workload
  parameters, and 40-row telemetry provenance;
- **T28, T29** designation of the authoritative resolver/runtime tables
  (recommendation from our side: designate the 2026 thesis tables
  authoritative and delete the legacy tables with a one-sentence
  supersession note — but the raw artifacts live with their owners);
- **T30, T32** result figures (need the campaign's raw predictions);
- **T31** GPU power-subset provenance.

---

## Experiment results (T33)

All numbers: `api/federation_experiment_results.json` (mean over seeds
{11,22,33,44,55}, 300 auctions/run, warm start 30%, σ_true = 0.15; the file
also freezes the full auction config used). These are **simulations over
fixture-derived fleets driving the production allocator/validator/settlement
code** — not physical multi-site measurements; the paper must label them as
such.

### Oracle phase (T23, RQ3) — policies on true values, N = 50

| Policy | Cost/run | Completion (s) | CO2 (g) | Energy (kWh) | HHI | Jain |
|--------|---------:|---------------:|--------:|-------------:|----:|-----:|
| ours: price    | **0.0111** | 12016 | 54.5 | 0.088 | 0.38 | 0.06 |
| ours: co2      | 0.0229 | 50952 | **3.9** | 0.127 | 0.77 | 0.03 |
| ours: time     | 0.0181 | **266** | 30.3 | 0.080 | 0.14 | 0.15 |
| ours: energy   | 0.0175 | 10268 | 19.4 | **0.057** | 0.46 | 0.05 |
| ours: balanced | 0.0187 | 379 | 15.0 | 0.067 | 0.17 | 0.12 |
| round robin    | 0.2338 | 12548 | 646.5 | 1.180 | 0.02 | **1.00** |
| random         | 0.2444 | 15025 | 648.3 | 1.202 | 0.02 | 0.86 |
| least loaded   | 0.0713 | 1284 | 145.4 | 0.337 | 0.03 | 0.81 |
| fastest exec   | 0.0188 | 5924 | 26.0 | 0.068 | 0.38 | 0.06 |

- Each single-attribute mode wins its own attribute (bold); **balanced avoids
  the catastrophic failure modes of every specialist**: it is within 1.69× of
  the best cost, 1.43× of the best completion, 1.19× of the best energy, and
  3.88× of the best CO2 (exact ratios from the results JSON), vs 12–43×
  cost/CO2 degradations for naive baselines. (An earlier draft of this bullet
  said "within 1.4× on every attribute" — that was wrong for cost and CO2;
  corrected 2026-08-20.)
- Scale: balanced cost/completion improve with N (N=10: 0.0393/4157 s;
  N=50: 0.0187/379 s; N=100: 0.0168/300 s) — more heterogeneity to select
  from; round robin stays ~12–16× more expensive at every N.
- **Honest trade-off to report:** procurement concentrates load on the best
  nodes (Jain 0.03–0.17 vs 1.0 for round robin; co2 mode is the most
  concentrated, HHI 0.77). Fairness/capacity spreading is not an objective
  of the current score — state this in the paper.

### Noise phase (T24, RQ4) — allocation on noisy predictions, accounting on truth (N = 50, balanced)

| Scenario | Cost regret | Completion regret | Deadline misses |
|----------|------------:|------------------:|----------------:|
| σ=0.15 | +0.1% | −0.7% | 0 |
| σ=0.30 | +1.6% | −1.6% | 0 |
| σ=0.50 | +4.0% | −0.1% | 0 |
| σ=0.30, optimistic bias 0.8 | −18.0% | −4.6% | 0 |

- Degradation is graceful: even 50% multiplicative prediction error costs
  the client ≤ 4% vs the oracle — second-score settlement dampens error
  (you pay a bound derived from the runner-up, not your own noisy quote).
- The optimistic-bias row shows an *apparent* cost improvement — everyone
  under-quotes, so the clearing prices drop; the paper must present this
  together with the strategic phase, where enforcement is what makes
  systematic under-quoting unprofitable.
- Deadline misses are 0 because the chosen deadline (2× median completion
  scale) is loose at N=50; tighter-deadline sweeps are future work.

### Strategic phase (T25, RQ5) — 30% dishonest nodes, N = 50, honest noise σ=0.15

| Scenario | Dishonest win share | Dishonest net utility | Client cost / delivered job | False-pos penalties |
|----------|--------------------:|----------------------:|----------------------------:|--------------------:|
| under-quote m=0.5, enforcement OFF | 0.81 | −1.08 | — | 0 |
| under-quote m=0.5, enforcement ON  | **0.23** | −1.03 | — | 29 |
| non-delivery, enforcement OFF (old protocol) | 0.81 | **+1.62 (profitable)** | 0.0395 | 0 |
| non-delivery, enforcement ON | **0.27** | **−0.66 (−EV)** | **0.0118** | 29 |

- **The paper's central RQ5 claim is demonstrated**: under the old
  immediate-payment protocol, take-the-money-and-run is profitable (+1.62)
  and 81% of auctions go to attackers, with only 56/300 workloads actually
  delivered. Escrow + reconciliation + reputation flips the attack to
  −0.66, cuts attacker wins to 27%, restores 220/300 deliveries, and cuts
  client cost per delivered workload 3.3×.
- Under-quoting with delivery is self-defeating under Vickrey-style
  settlement even without enforcement (competing under-quoters cannibalize
  the clearing price); enforcement's contribution there is adverse-selection
  control (win share 0.81 → 0.23) and reputation-driven exclusion.
- **False positives / winner's curse:** ~29 of ≈230 honest wins (~13%) get
  penalized at τ = 0.2798 — higher than the naive 5% because winners are
  disproportionately low-noise-draw bids (selection effect). τ calibrated on
  the *population* honest residual underestimates the *winner-conditional*
  rate. Report this as a calibration finding.
- τ/k sweep (f=0.3, m=0.5, enforcement ON) — under-quoting is −EV in every
  cell; τ controls the detection/false-positive trade-off:

| | k=0.5 | k=1.0 | k=2.0 | False-pos |
|---|------:|------:|------:|----------:|
| τ=0.10 | −0.38 | −0.47 | −0.49 | 124 |
| τ=0.28 (frozen) | −0.69 | −0.84 | −0.91 | 28 |
| τ=0.50 | −1.68 | −2.02 | −2.33 | 2 |

  (Large τ penalizes rarely but keeps attackers eligible longer, so they
  accumulate more −EV wins — hence the more negative utility.)

### Ablation phase (T26) — balanced mode, N = 50

| Configuration | Completion (s) | Cost | CO2 (g) | Stale failures | Fallbacks |
|---------------|---------------:|-----:|--------:|---------------:|----------:|
| full system | 379 | 0.0187 | 15.0 | 0 | 0 |
| no queue estimate | **7949** | 0.0188 | 11.1 | 0 | 0 |
| no confirmation (15% stale winners) | 358* | 0.0188 | 14.4 | **45** | 0 |
| with confirmation (15% stale winners) | 383 | 0.0187 | 15.9 | **0** | 57 |
| no carbon objective | 333 | 0.0169 | **26.5** | 0 | 0 |
| no transfer term (50% uncached) | 409 | 0.0186 | 15.7 | 0 | 0 |
| with transfer term (50% uncached) | 404 | 0.0188 | 15.7 | 0 | 0 |

- Queue estimate is the single most valuable signal: removing it degrades
  completion **21×** (379 → 7949 s).
- Confirmation converts 45 failed allocations per 300 into 0, at the cost
  of 57 fallback steps and no measurable cost/completion penalty.
  (*the no-confirmation completion mean excludes its 45 failed rounds —
  survivor bias; failures are the story there.)
- Removing the carbon objective nearly doubles operational CO2 (15.0 →
  26.5 g) for a 10% cost gain — the explicit carbon-price trade-off.
- The transfer term at 50% uncached yields only a small completion gain
  (404 vs 409 s) at this image size (38 s pull vs ≈380 s completions);
  honest to report as marginal at these scales.
- `no reconciliation` / `no reputation` are the enforcement-OFF arms in the
  strategic phase above; `no static analysis` and `linear-only runtime` are
  prediction-side ablations owned by the co-author artifacts.

---

## Paper edits implied by this work (for the LaTeX revision)

1. §4.4/Fig. 7: the "implemented prototype" panel now includes
   multi-attribute clearing, confirmation, escrow, reconciliation,
   penalties, and reputation — the right-hand "target" panel is largely
   implemented (remaining "proposed": Tier B chaincode, signatures, random
   audits, attested telemetry).
2. §6.1: rewrite from the T15 frozen policy; §6.2: cite
   `auction_config.json` bounds + calibration rules; drop the red TODOs.
3. §5.3/§5.4: describe the implemented path per T9/T10/T11 above.
4. §5.4: cite the reference-table provenance + "static snapshot, no
   temporal resolution" statement (T12); embodied sensitivity table (T13).
5. §5.5: Q̂ is orchestrator-stamped (not self-reported) + modeled transfer
   term (T14).
6. §6.3–§6.5: replace "Proposed" statuses with implemented + the frozen
   parameter table (T17/T18); note the winner's-curse effect on
   false-positive penalties (τ calibrated on the population underestimates
   the winner-conditional rate — visible in the strategic-phase results).
7. §7 Table 9: update rows per the status table above; document
   `LEDGER_SCALE` and the timer-only 90 s finalisation (T19).
8. §8/§9: replace the RQ3–RQ5 TODO blocks with the §Experiment results
   below (clearly labeled as simulation on fixture-derived fleets).
