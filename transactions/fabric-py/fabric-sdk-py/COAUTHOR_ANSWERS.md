# Answers to the manuscript-revision questions (Q1–Q32)

Prepared 2026-08-20 by Polyneikis Krimitsas ("Student 2") from the code and
result files in `transactions/fabric-py/fabric-sdk-py/` of the ECEDiTS repo.
Every answer below was re-verified against the current working tree, not
quoted from memory. Where something was **not measured or not implemented**,
the answer says so explicitly; a consolidated list of those items is in the
final section ("Not implemented / not measured — write as limitations").

Conventions used below:

- "the harness" = `api/run_federation_experiment.py` (the offline federation
  experiment suite); it drives the **production** allocator/validator/
  settlement code in `api/resources1.py` — no re-implementation.
- "the results JSON" = `api/federation_experiment_results.json`.
- "the fixture" = `test/fixtures/worker/bids_fixture.json` (50 real
  `find_price()` outputs over the node list `nodes_50.json`).
- All experiments: 300 auction rounds per run, 60 s apart, seeds
  {11, 22, 33, 44, 55} (τ/k sweep: first 3 seeds only).

> **New since the report:** the harness now persists the raw per-seed
> observations. Every aggregated cell in the results JSON carries a
> `"_per_seed"` list (one entry per seed, in seed order) next to the
> `{"mean", "ci95"}` fields. The re-run was verified to reproduce every
> previously reported mean and CI **bit-identically** (the simulation is
> fully deterministic given the seeds), and `api/test_accounting.py` still
> passes 24/24. This answers the raw-data parts of Q6, Q14, and Q22 directly
> from the file rather than by promise.

---

## Q1 — Which system is the end-to-end prototype?

**A.** The live implementation in this repo uses:

- **linear runtime scaling only**: `T̂ = client_time × score(client_cpu) /
  score(node_cpu)` (`find_price.py:136`); there is no extended runtime model
  anywhere in this repo;
- **a generic MLP power model** (`mlp_power_predictor.pth`, details in Q28);
  there is no LightGBM/PM100 pipeline in this repo;
- **the GPT-4.1 + PassMark-snapshot path** for CPU-score resolution
  (`find_price.find_cpu_score`); there is no hardware-name resolver from
  Student 1 in this repo.

This was established by exhaustive grep during the July TODO triage (see
`TODO_IMPLEMENTATION.md`, "out of scope" rows): none of Student 1's resolver,
extended runtime model, or PM100 LightGBM artefacts exist in this repository,
and nothing here imports them. Option B is false.

## Q2 — May the integration sentence be written?

**Yes.** The sentence is accurate. A slightly tighter variant, if you want
it: *"The separately evaluated prediction components and the end-to-end
scheduling prototype share a common bid-construction interface
(`find_price()`), but have not yet been integrated into a single
deployment."* The shared interface is real: any predictor that returns
`execution_time_s` and `predicted_power_kW` slots into the same bid
arithmetic that L1 validation recomputes.

## Q3 — Contribution emphasis

Recommendation: **the implemented procurement/accountability mechanism as
the primary contribution, with prediction as supporting component
evidence.** That is what the evidence base supports: all experimental claims
in this repo (RQ3–RQ5: policy comparison, noise robustness, strategic
enforcement, ablations) exercise the auction + accountability layer, while
the prediction components here are placeholders (linear scaling; an MLP that
is implemented but unevaluated — see Q28/Q29). Presenting prediction as
co-equal would rest the claim on the component with the weakest evidence.

## Q4 — Author metadata

**Not available from the repository — author-group decision.** Names/order,
affiliations, corresponding author, funding, competing interests, and CRediT
must come from the authors. (These are exactly the four TODOs T35–T38 marked
"author administrivia" in `TODO_IMPLEMENTATION.md`.) From my side: I can
draft my own CRediT entry once the group fixes the format.

---

## Q5 — Repository snapshot, file inventory, commit hash

The report (`TODO_IMPLEMENTATION.md`, 2026-07-30) and these answers are
based **entirely on one snapshot**, now committed on branch
`feat/polinikis-work` of `github.com/thodpap/ECEDiTS` as commit
**`fd17dfab12b54fab66ad5b5593f6526879d99f3d`** (2026-08-20). Yes — the
report is based entirely on that commit: it contains every file listed
below, and everything regenerates deterministically from them. (A hash
cannot reference its own commit, so this sentence was stamped in the
immediate follow-up commit on the same branch; the snapshot commit is the
one above.)

All requested files exist, under `transactions/fabric-py/fabric-sdk-py/`:

| Requested | Path |
|---|---|
| experiment driver | `api/run_federation_experiment.py` |
| results | `api/federation_experiment_results.json` (now incl. per-seed raw data) |
| frozen config | `api/auction_config.json` |
| calibration | `api/calibrate_auction.py` |
| reference tables | `test/fixtures/worker/reference_data.py` (loaded by orchestrator via `api/reference_data.py`) |
| allocator + settlement + reputation | `api/resources1.py` (single module: ranking, critical price, L1/L2/L3, reconcile, reputation) |
| live orchestrator (escrow/confirmation/settlement wiring) | `api/server.py`, plus `api/api.py` (REST), `api/settlement_client.py` |
| tests | `api/test_accounting.py` (24 tests, all passing) |
| fleet fixture | `test/fixtures/worker/nodes_50.json` |
| bid fixture | `test/fixtures/worker/bids_fixture.json` (+ `build_bid_fixture.py`, `cpu_scores_cache.json`) |
| protobuf schema | `api/test.proto` (+ regenerated `test_pb2*.py`) |
| power-model code | `test/fixtures/worker/power_mlp.py`, `model_test.py`, `find_price.py` |
| power-model checkpoint | `test/fixtures/worker/mlp_power_predictor.pth` — **see warning** |

**Three practical warnings before the push:**

1. **The checkpoint will NOT be in the commit by default.** The repo's
   `.gitignore` (line 3, `*.pth`) ignores it, so `mlp_power_predictor.pth`
   (11.2 MB) is untracked. Either `git add -f` it or attach it to the
   archival deposit (Q7). Without one of those, "checkpoint provided" is
   false.
2. `test/fixtures/worker/.env` (contains the OpenAI API key) is correctly
   gitignored (`*.env`) and will not be pushed. Do not force-add it.
3. `cpu_list.html` (the PassMark snapshot, 1.19 MB) **is already tracked**
   and will be public on push — see the licensing caveat in Q31.

## Q6 — Raw per-seed results; identical conditions across policies

**Per-seed observations are now in the results JSON**: every aggregated cell
has a `"_per_seed"` array with the full per-seed summary (all metrics), in
seed order [11, 22, 33, 44, 55]. Example (oracle, N=50, balanced,
`mean_client_cost` per seed): 0.017711, 0.018357, 0.019369, 0.018669,
0.019476 → mean 0.018716.

**Identical conditions across policies: yes, exactly.** For a given (seed,
fleet size): the fleet composition, the initial 30 % busy state, the
per-round TRUE attribute draws, and the per-round prediction-noise draws are
all generated from the same seeded `random.Random` stream **before** the
policy is consulted, and no policy consumes randomness (the "random"
baseline uses its own RNG seeded from `(auction_id, round)`). Arrival times
are deterministic (t = 60·r). So all nine policies at a given (N, seed) see
byte-identical exogenous inputs; only the **endogenous** queue evolution
differs (each policy's own past allocations determine its nodes' waiting
times — which is the quantity under study). This is verifiable: the re-run
reproduced every mean/CI bit-identically.

## Q7 — Repo URL, licence, availability statement, DOI

- URL: `https://github.com/thodpap/ECEDiTS` (the prototype lives under
  `transactions/fabric-py/fabric-sdk-py/`). Whether it is/will be public is
  an author decision.
- Licence: the `fabric-sdk-py` subtree carries **Apache-2.0** (it is a fork
  of Hyperledger's fabric-sdk-py and retains its LICENSE). **The ECEDiTS
  repo root has no top-level LICENSE file** — one should be added before the
  availability statement promises open code.
- **No Zenodo DOI or other permanent archive exists yet.** Recommendation:
  at submission freeze, tag the commit and deposit a Zenodo snapshot
  (include the `.pth` checkpoint there, solving the Q5 warning), then cite
  the DOI + commit hash in the availability statement.
- Safe statement today: code, fixtures, frozen configuration, experiment
  driver, and full results (incl. per-seed raw data) are in the repository;
  the physical measurement data is **not** in this repository (co-author
  artefact).

---

## Q8 — How the 300 workloads per run are generated

- **One workload per round, single workload family.** Every round submits
  the *same reference service* the fixture was built for: reference CPU
  `"12th Gen Intel Core i7-12650H"`, reference runtime `1000 s` (the
  committed `CLIENT_CPU`/`CLIENT_TIME` in `build_bid_fixture.py`). There are
  **no** per-workload families and **no** distributions over CPU/GPU/memory
  requirements, container size, deadline, budget, or reference hardware —
  those are all fixed constants.
- What varies per round is the **environment**: node i's TRUE runtime =
  (fixture base runtime of its template) × LogNormal(0, σ=0.15), drawn
  fresh each round; TRUE price/energy/CO2 = base × a **shared** per-node
  LogNormal(0, 0.15) factor (so price, energy, and CO2 co-vary, as they
  physically do; runtime has an independent draw). Base runtimes span
  258.2 s (EPYC 7763) to 25 638.5 s (Raspberry Pi 4).
- **CPU-only.** No GPU jobs exist anywhere in the simulation.
- **Deadline/budget:** `deadline_s` is used **only in the noise phase**
  (1999.54 s = 2× the median base runtime of the N=50 probe fleet; used for
  miss *counting*, and it also feeds the feasibility filter). `max_budget`
  is implemented in `filter_feasible()` but **never exercised** in the
  experiments (always 0 = disabled).
- **Rejected/unallocated:** `no_winner = 0` in every oracle, noise, and
  strategic cell (nothing was ever infeasible or unallocated). The single
  exception is the `no_confirmation` ablation arm, where ≈45/300 rounds fail
  because the stale award simply dies (that is the point of that arm; those
  rounds are excluded from the completion/cost means — flagged as survivor
  bias in the report).

## Q9 — Federation construction

- **N ∈ {10, 50, 100} counts bidding worker nodes.** Each node is one
  independent provider with its own CPU model, location, tariff, PUE, and
  grid intensity — i.e., in the paper's terms each node stands for one
  administratively independent (single-machine) cluster. There is **no**
  multi-node cluster grouping in the simulation.
- **Fleet construction:** each node is drawn (with replacement) from the 50
  committed fixture templates (`build_fleet`, `rng.choice`). N=100 therefore
  contains duplicated hardware/location profiles with distinct identities
  and independent queues/draws. N=10 subsamples — which is why N=10 has
  visibly wider CIs (fleet composition luck).
- **One job at a time per node**, FIFO: the schedule keeps a busy-until time
  per node; a busy node can still win, and the job then waits exactly the
  orchestrator-stamped waiting time. Completion = waiting + runtime
  (+ image pull where applicable).

## Q10 — Arrivals, queues, warm start

- **Inter-arrival is deterministic: exactly 60 s** (t = 60·r). Not Poisson.
- **Queue evolution:** winner's `busy_until ← t + waiting + TRUE runtime
  (+ TRUE pull time if truly uncached)`; the next round's waiting for that
  node is `max(0, busy_until − t)`. Nodes execute serially; different nodes
  overlap freely.
- **Warm start:** at t=0 each node is busy with probability 0.3; its
  remaining busy time is `base_time × (1 − U)` with U ~ Uniform(5 %, 95 %)
  completion — i.e., a job of its own typical size at a uniformly random
  progress point.

## Q11 — What "oracle phase" means exactly

- In the oracle phase the prediction noise is **zero** (σ_pred = 0), so each
  bid equals that round's **TRUE realized values** exactly: runtime, energy,
  operational CO2, and price. Waiting time is stamped by the orchestrator
  from its own (exact) schedule — known without error in every phase.
  Transfer time: all images are cached in the oracle phase (no transfer
  term). Carbon intensity is a static table lookup (Q31) — there is no
  "true vs predicted" notion for it beyond the CO2 attribute itself.
- **σ_true = 0.15 does not model error in the oracle phase.** It generates
  the *ground truth itself*: TRUE values vary per round around each node's
  fixture base (environment/load variation). Oracle bids quote those true
  realizations perfectly; the phase isolates *scheduler* quality from
  *predictor* quality. (The same σ_true operates identically in all phases;
  the noise phase adds prediction error ON TOP of it.)
- One honest nuance: the oracle knows each round's realization, but has no
  cross-round foresight (it cannot anticipate future arrivals).

## Q12 — Baseline definitions (exact, from `resources1.py`)

All baselines run **after the same feasibility filter** as the auction, and
all pay **own bid** (no second-score settlement):

- **Round Robin**: bidders sorted by address; winner = position
  `r mod N` for round r.
- **Random**: uniform over the address-sorted feasible bids; RNG seeded by
  `(auction_id, round)` so runs are reproducible.
- **Least loaded**: minimum orchestrator-stamped waiting time
  (`waiting_time_s`); sha256 tiebreak.
- **Fastest execution**: minimum **predicted runtime** (`expected_time`) —
  **yes, it ignores waiting time and the transfer term entirely.** That is
  deliberate: it is the "naive speed" strawman.
- **Earliest completion was evaluated separately**: it is exactly the
  auction's **time mode** (w = (1,0,0,0)), which minimizes waiting + runtime
  + transfer. In the N=50 oracle table: fastest-exec completion 5 924 s vs
  time-mode 266 s — the gap *is* the queue-awareness result.

---

## Q13 — Units and denominators of every metric

All "mean_*" metrics are **per-workload means within one 300-round run**,
then averaged across seeds (never run totals, except where named "total"):

| Metric | Unit | Denominator / inclusion rule |
|---|---|---|
| `mean_client_cost` ("Cost/run" in the report tables) | **USD per allocated workload** | mean over rounds with a winner of (final settled price − any refund). Under enforcement-OFF non-delivery, the client's unrecovered payment **is included** (that is the harm being measured). |
| client cost per **delivered** workload (strategic tables) | USD | `client_total_cost / (decided − nondelivery_rounds)`; `client_total_cost` is the **run total** in USD. |
| `mean_completion_s` | s | mean **submission→completion** (waiting + true runtime + true pull) over **delivered** workloads only. Protocol latencies (auction round-trip, confirmation, settlement) are **not** included — not modeled. |
| `mean_waiting_s` | s | same denominator as completion. |
| `mean_energy_kwh` | facility kWh **per delivered workload** | mean, not total. |
| `mean_co2_g` | **operational** gCO2eq per delivered workload | mean, not total. Embodied is never in this metric (T13). |
| `deadline_miss`, `stale_failures`, `fallbacks`, `false_positive_penalties`, `no_winner`, `nondelivery_rounds`, `decided`, `dishonest_wins` | counts | per 300-round run. |
| HHI, Jain | dimensionless | see Q15. |

**Exclusions:** `no_winner` rounds are excluded from every mean; non-delivery
rounds are excluded from completion/energy/CO2 means (nothing ran) but
**included** in the cost accounting as described above.

## Q14 — CIs, per-seed values, method

- **The CIs exist and always did** — every metric in the results JSON is
  stored as `{"mean", "ci95"}`; the report's Markdown tables printed only
  the means (an omission of the tables, not of the data). Use the JSON.
- **Per-seed observations are now also in the JSON** (`"_per_seed"`, Q6).
- **CI method: normal approximation** — `ci95 = 1.96 · s / √n` with s = the
  sample standard deviation across seeds, n = 5 (n = 3 for the τ/k sweep).
  It is *not* Student's t; at n=5 a t-based interval would be ≈42 % wider
  (t₀.₉₇₅,₄ = 2.776). Since the per-seed values are now published, you can
  recompute t-based or bootstrap CIs directly; if the manuscript states a
  method, state "normal approximation, n=5" or recompute — do not call the
  stored ones t-intervals.
- Honest flag: some strategic-phase CIs are wide (e.g. dishonest win share
  0.814 ± 0.363 across seeds) because fleet composition varies per seed.
  Report them; they do not change the sign of any headline claim (the
  non-delivery utility flip is +1.62 ± 0.75 → −0.66 ± 0.31).

## Q15 — HHI and Jain

Both are computed over **per-node allocation counts** (auction wins,
including non-delivered awards), not completed jobs, runtime, or resource
consumption:

- `HHI = Σᵢ (wᵢ / W)²` over nodes with wᵢ > 0 wins, W = total wins.
- `Jain = (Σᵢ xᵢ)² / (N · Σᵢ xᵢ²)` over **all N fleet nodes, zero-win nodes
  included** (the vector is padded with zeros).
- Both are computed **per seed and then averaged** (mean ± ci95 across
  seeds), like every other metric.

## Q16 — The "within 1.4×" claim

**Your arithmetic is right and the table is right; the sentence was wrong.**
Exact ratios of balanced vs the best value per attribute (oracle, N=50):
cost **1.685×**, completion **1.425×**, energy **1.185×**, CO2 **3.882×**.
"Within 1.4×" holds only for completion and energy. I have already corrected
the sentence in `TODO_IMPLEMENTATION.md` (with the exact ratios and a note
that the earlier phrasing was wrong). For the manuscript, either drop the
claim or replace it with the exact statement: *balanced stays within 1.7× of
the best cost, 1.5× of the best completion, and 1.2× of the best energy,
and within 3.9× of the best CO2, while naive baselines degrade cost and CO2
by 12–43×.*

---

## Q17 — What receives noise, exact formula

Noise applies to the **bid-quoted predictions of the four attributes**, per
node, per round, multiplicatively:

```
PRED_a = TRUE_a × exp(ε_a) × bias,   ε_a ~ N(0, σ²) i.i.d.
```

- Each of the four attributes (**price, CO2, energy, runtime**) gets an
  **independent** ε draw (no cross-attribute correlation in the prediction
  error; note the TRUE values of price/energy/CO2 are correlated by
  construction, Q8).
- **Not noised:** waiting time (orchestrator-stamped from the true
  schedule), transfer time, and the reference tables (carbon intensity,
  tariffs, PUE) — the latter enter only through the CO2/price/energy
  attributes as a whole.
- **No clipping** (lognormal is already positive), no truncation.
- **"Optimistic bias 0.8"** = the multiplicative factor `bias = 0.8` applied
  to every predicted attribute: the node systematically quotes 20 % lower
  (faster/cheaper/cleaner) than truth, on top of the random error. bias = 1
  in all other cells.
- Outcomes are **always accounted on TRUE values** regardless of what was
  quoted.

## Q18 — Regret definition; negative values

```
regret_metric_% = 100 × (mean_metric(noisy cell) / mean_metric(σ=0 cell) − 1)
```

computed **per weight mode** against an *in-phase* σ=0 oracle run on the
**same fleets, seeds, and true-value draws**. So it is relative cost /
completion degradation vs the same policy with perfect predictions — not
distance to a global optimum.

**You are right about negative values, and the effect is large in price
mode**, which the report tables did not show (they showed balanced only).
Full picture (N=50): price-mode "regret" is **−4.9 % / −14.8 % / −31.6 %**
at σ = 0.15/0.30/0.50 — noise + selection systematically picks optimistic
draws, the client pays less, but deadline misses appear (17 / 20.8 / 8.4
per 300, vs 0 in balanced) and under enforcement those winners would be
penalized (this is exactly the winner's-curse mechanism quantified in the
strategic phase). Please do **not** present negative values as "the system
beats its own oracle"; present them as optimistic-selection artefacts, with
the miss counts alongside. Balanced-mode values (+0.1 %, +1.6 %, +4.0 %,
and −18.0 % under bias 0.8) are the honest headline row.

## Q19 — Second-score vs own-bid under identical noise

**Not evaluated.** No experiment ran the same multi-attribute allocation
with own-bid payment under noise; the own-bid payers in the suite are the
*baseline allocation rules*, which differ in allocation too, so they cannot
isolate the settlement rule. The causal claim that second-score settlement
"dampens prediction error" is a mechanism argument (the payment derives from
the runner-up's quote, not the winner's noisy quote), not an experimental
finding. Please weaken it to the observed robustness (≤4 % balanced-mode
cost regret at σ=0.5), or we can add the own-bid arm later — it is a
~5-line harness change, but it is **not currently implemented**.

---

## Q20 — Dishonest "net utility": formula and units

Per seed, in **USD summed over the 300-round run**, over the dishonest set D:

```
U_D = Σ_{r ∈ wins(D)} [ pay_node(r) − slash(r) ]  −  Σ_{r ∈ delivered_wins(D)} TRUE_price(r)
```

- `pay_node`/`slash` come from the production `reconcile()` (enforcement ON)
  or are `final_price` / 0 (enforcement OFF = paid immediately, never
  reconciled).
- The subtracted execution cost is the node's **TRUE price for that round**,
  i.e. `TRUE facility_energy_kWh × PUE-corrected tariff` — the node's
  cost-based price in the accounting model (`find_price` builds price as
  facility energy × electricity tariff, with no margin). It is a **simulated
  accounting-model cost, not an assumed private economic cost** — say so in
  the manuscript.
- Non-delivered wins subtract **no** execution cost (nothing ran) — that is
  what makes the attack profitable without enforcement.
- `honest_net_utility` is the same formula over the complement set. Values
  reported are means (± ci95) across 5 seeds; per-seed values now in JSON.

## Q21 — What enforcement OFF disables

Enforcement OFF disables, **as one bundle**: (a) the reputation eligibility
gate, (b) escrow-based reconciliation (the node simply receives
`final_price` immediately), (c) deviation penalties and slashing, (d)
client refunds, (e) reputation updates and decay. **Confirmation is a
separate flag** and is ON in both strategic arms (it is ablated separately,
with 15 % stale winners, in the ablation phase). Stake/collateral checks are
not simulated at all (Q27).

**Your attribution constraint is correct and should go in the manuscript as
stated:** the strategic-phase improvement is attributable only to the
combined accountability protocol. Partial attribution available elsewhere:
the ablation phase isolates confirmation, queue estimate, transfer term, and
carbon objective; the τ/k sweep isolates the penalty calibration *within*
the enabled bundle. There is **no** escrow-only, penalties-only, or
reputation-only arm.

## Q22 — Are the strategic numbers means? CIs and denominators

Yes — means across 5 seeds (τ/k sweep: 3 seeds). Exact values with CIs and
denominators (all N=50, f = 0.3 unless noted; per-seed vectors in JSON):

| Quantity | Value ± ci95 | Denominator |
|---|---|---|
| attacker win share, non-delivery, enf OFF | 0.814 ± 0.363 | dishonest wins / 300 decided |
| attacker win share, non-delivery, enf ON | 0.266 ± 0.127 | same |
| deliveries, non-delivery enf OFF | 56 of 300 (nondelivery_rounds 244) | 300 decided rounds |
| deliveries, non-delivery enf ON | 220 of 300 (nondelivery_rounds 80) | same |
| dishonest net utility, enf OFF | **+1.6195 ± 0.7481 USD**/run | run total, Q20 |
| dishonest net utility, enf ON | **−0.6580 ± 0.3141 USD**/run | same |
| false-positive penalties, enf ON | 29.0 ± 6.9 | count per 300 rounds; "false positive" = SETTLED_PENALIZED on an honest winner |
| client cost per delivered, enf OFF → ON | 0.0395 → 0.0118 USD | `client_total_cost`/delivered: 2.2032 ± 0.5494 / 56 → 2.6040 ± 0.2815 / 220 |

The win-share CIs are wide (fleet-composition variance across seeds); the
sign of the utility flip is stable in every seed (per-seed enf-ON values:
−0.76, −0.73, −0.17, −0.49, −1.14).

## Q23 — Missing cost-per-delivered for under-quote rows

It was omitted from the report table only because every under-quote round
delivers (nondelivery_rounds = 0), so it seemed redundant — but it **is
available** from the raw output: `client_total_cost / 300`. Values:

| Scenario (f=0.3, m=0.5) | client_total_cost (USD/run) | per delivered (USD) |
|---|---|---|
| enforcement OFF | 2.2032 ± 0.5494 | **0.0073** |
| enforcement ON | 2.8648 ± 0.2085 | **0.0095** |

(For f=0.1, m=0.5: 0.0086 OFF → 0.0103 ON; f=0.1/0.3 with m=0.7: 0.0098/
0.0084 and 0.0092/0.0074.) Note the honest reading: with *delivering*
under-quoters, enforcement makes the client pay slightly **more** — it
excludes cheap-but-lying nodes and penalizes false positives; the client's
gain from enforcement is in the non-delivery scenario, not this one.

## Q24 — Sweep beyond f=0.30, m=0.50

**A fuller grid exists than the report highlighted.** Evaluated: under-quote
{f=0.1, 0.3} × {m=0.5, 0.7} × {enf OFF, ON}; non-delivery {f=0.1, 0.3} ×
{enf OFF, ON}; plus τ ∈ {0.10, 0.2798, 0.50} × k ∈ {0.5, 1, 2} at f=0.3,
m=0.5, enf ON. All cells are in `strategic.scenarios` /
`strategic.tau_k_sweep` in the results JSON with CIs and (now) per-seed
values. Headline stability: dishonest net utility is negative in **every**
under-quote cell, and non-delivery flips from +1.85/+1.62 (f=0.1/0.3, OFF)
to −0.26/−0.66 (ON). It is fair to describe f as sampled at two points and
m at two points — representative coverage, not a dense sweep; magnitudes
outside {0.5, 0.7} were **not** evaluated.

## Q25 — Stake 3.017 USD vs payments of 0.01–0.04 USD

**Confirmed, and intentional — with the rationale worth stating.** The
frozen rule (`calibrate_auction.py`) is `stake = 2 × p95(fixture bid price)`
= 2 × 1.5084 = **3.016883 USD**. It is a **per-node collateral** sized to
cover the worst-case *per-job* slash — the slash cap is 1× the bid, and
fixture bids range up to 2.015 USD — with headroom, for whatever job the
node might win. Winning *payments* are 0.007–0.04 USD because procurement
systematically selects the cheapest nodes; the stake is calibrated to the
offer-space bound, not to the winner distribution. So yes, the ratio
(~75–400× a typical payment) is a real capital-inefficiency observation:
one sentence in the manuscript should present stake sizing as bid-bound
collateral and flag the stake-to-typical-payment ratio as a deployment
parameter (per-job proportional staking is an alternative we did not
implement).

## Q26 — Reconciliation without RAPL: exact fallback

From `resources1.reconcile()` (unit-tested in `test_accounting.py`):

```
δ_time = (T_reported − T̂_bid) / T̂_bid          # T̂_bid = bid expected_time
```

When `energy_available` is false the settlement uses δ = δ_time and is
marked `energy_verified = false` (surfaced in the SettlementResult — never
silently presented as measured). Then identically to the energy path:

- δ ≤ τ (=0.2798): honest — node receives the full escrow.
- δ > τ: `pay_node = min(escrow, b)`;
  `slash = min(k·(δ−τ)·b, 1.0·b)`;
  client refund = `(escrow − pay_node) + min(slash, (δ−τ)·b)`;
  treasury gets the remainder of the slash. (b = the winner's bid price;
  in the energy path the compensation term uses the measured overage
  `max(realized_price − b, 0)` instead of `(δ−τ)·b`.)
- Missing report by the deadline (3× expected time + waiting) or
  exit_code ≠ 0: non-delivery — full escrow refund, slash = 1.0·b,
  reputation delta 1.0.

The energy path, for contrast: `realized_price = RAPL_kWh × PUE × tariff`,
`δ_cost = (realized_price − b)/b`. (The live worker also reports a marginal,
idle-corrected energy figure; reconciliation currently uses **total** RAPL
energy, not the marginal one.)

## Q27 — Trust assumptions; fail-open

**Yes — in the simulation, telemetry, node identities, and execution reports
are assumed trustworthy**, maximally so: reports are constructed so the
realized cost equals the simulated ground truth (the reconciler sees exact
truth). Collateral is assumed available; **the Fabric ledger is not in the
experiment loop at all** — the stake query and its fail-open path are
**bypassed, not simulated**. (The fail-open exists only in the live server:
`server.py` `_stake_ok()` — a stake *query failure* proceeds fail-open with
a logged warning; a *readable but insufficient* balance denies the award and
triggers the fallback chain.) Additionally, bid signatures
(`node_pubkey`/`bid_signature`) are transported but **not verified** in v1.
All of this belongs in the threat-model/limitations paragraph: the
accountability results quantify incentive alignment given honest telemetry
transport, not tamper-proof measurement.

---

## Q28 — The MLP: everything that is in the repo

From `power_mlp.py`, `model_test.py`, and inspection of the checkpoint
bundle (`torch.load`):

- **Features (20 699 total)**: 7 numeric — `cores_per_task, num_cores_req,
  num_gpus_req, num_nodes_req, mem_req, num_tasks, run_time` — z-scaled with
  stored means/scales; plus one-hot encodings of 3 categoricals — `shared`
  (3 values), `priority` (thousands of distinct scheduler-priority values),
  `partition` — totalling 20 692 OHE columns.
- **Target**: node power in **Watts**, standardized (stored target_mean =
  721.97 W, target_scale = 190.04 W); `predict_power()` un-scales and
  converts to kW.
- **Architecture**: Linear(20699→128) → ReLU → Dropout(0.3) →
  Linear(128→64) → ReLU → Dropout(0.3) → Linear(64→1); no batch-norm.
  Checkpoint `mlp_power_predictor.pth` (11.2 MB) holds the state dict +
  preprocessing constants (and is **gitignored** — Q5 warning).
- **Training dataset, training script, preprocessing pipeline, train/test
  split, and evaluation metrics: NOT in this repository.** The feature
  schema and the ~722 W mean node power are consistent with an HPC
  job-scheduler dataset of the PM100/Marconi100 class, but I cannot confirm
  provenance from this repo. If Student 1 has the training pipeline, those
  details must come from there; otherwise **your fallback wording is exactly
  right: "an implemented but unevaluated bid-construction component."**

## Q29 — Is the power estimate node-specific?

**Your suspicion is correct, and the fixture quantifies it.** The features
contain no hardware identity, and at bid time `get_system_features()` fills
every feature with constants except `run_time`. Consequently, across all 50
fixture nodes — Raspberry Pi 4 to EPYC 7763 — predicted power spans only
**0.5705–0.6125 kW** (9 distinct values, driven purely by the run_time
feature). Two implications to state plainly:

1. Node-to-node differences in energy/cost/CO2 come **almost entirely from
   runtime (CPU-score scaling), PUE, electricity tariff, and grid
   intensity** — not from predicted device power.
2. The absolute power level (~0.59 kW) is HPC-node scale and is not a
   plausible device power for a Raspberry Pi or a laptop — a scale mismatch
   from training-domain transfer.

This does not undermine the auction/accountability results (which hold for
whatever attribute values nodes bid, and account outcomes on ground truth),
but the manuscript must not imply the MLP provides per-device power
fidelity.

## Q30 — GPT-4.1 usage at bid time

Exact behavior of the live worker (`worker.py` → `find_price.py`):

- **Model/API**: OpenAI Chat Completions, `model="gpt-4.1"`,
  `temperature=0`, key from the gitignored `.env`
  (`OPENAI_API_KEY`).
- **What is sent**: the prompt template (`cpu_score_prompt.txt`), the CPU
  name being resolved, and the parsed rows ("name: score" lines) of the
  **local, committed PassMark snapshot** `cpu_list.html`. The model's job is
  fuzzy name→row matching; it returns the integer PassMark score.
- **Cache behavior — important correction to any "cache-first" description:
  the live worker path has NO cache.** Every live bid construction makes
  **two** API calls (client CPU + own CPU). Caching exists in exactly two
  places: (a) `build_bid_fixture.py` monkey-patches a disk cache
  (`cpu_scores_cache.json`) when building the committed fixture; (b) the
  orchestrator's L2 validation oracle (`api/reference_data.py:cpu_score`) is
  **cache-only** and never calls the API (unknown CPU ⇒ flag, not lookup).
- **Did the simulation invoke the API? No.** All experiments run from the
  committed fixture + score cache; zero OpenAI calls.
- **What leaves the node**: only the two CPU model strings (plus the
  PassMark rows, which are already public data) to the OpenAI API. No other
  local system metadata leaves the node during bid construction; the
  execution report goes only to the orchestrator.

---

## Q31 — Provenance of the reference tables

What is recorded (in `reference_data.py`, version `2026.07-r1`, content hash
`c23b4e4e57a65ccb` stamped into config and validation verdicts) vs what is
**not available**:

| Table | Unit | Recorded provenance | Exact URL / retrieval date / licence |
|---|---|---|---|
| PassMark snapshot (`cpu_list.html`, drives CPU scores) | PassMark CPU Mark (dimensionless) | local HTML snapshot committed to repo; file dated 2025-10-09 | **URL/date not recorded** (PassMark cpubenchmark.net CPU list). **Licence caveat: PassMark data is proprietary; a full HTML copy in a public repo is a redistribution risk — consider replacing with the derived `cpu_scores_cache.json` (10 scores) before making public.** |
| Electricity prices | USD/kWh, city-level | "typical grid retail prices, assembled July 2025 from public tariff aggregates (GlobalPetrolPrices-style)", rounded to 2 dp; default 0.20 | **not recorded** |
| PUE | facility/IT energy | operator-typical per metro; default 1.58 = Uptime Institute Global Data Center Survey 2023 global average | survey named, edition 2023; **URL/date not recorded** |
| Grid carbon intensity | gCO2eq/kWh, location-based annual average | ElectricityMaps yearly summaries / IEA country factors / ENTSO-E / EPA eGRID, 2023–2024 vintages; default 475 (IEA global) | source families + vintages recorded; **exact URLs/dates not recorded** |
| Embodied CO2 per CPU package | kgCO2eq | Boavizta datasets + vendor LCA/PCF (Apple/Dell/HP), order-of-magnitude; default 23 kg; SCI v1.1-style amortization (4 y, 0.5 util) | **not recorded** |

Honest wording for the manuscript: *static snapshots with stated source
families and vintages; exact retrieval URLs, dates, and licence terms were
not archived.* If reviewers demand exact citations, compiling them is an
author task (the values are typical enough to re-source), not a code task.

## Q32 — Overhead measurements

**Not available.** No end-to-end overhead was measured for bid construction,
validation, ranking, Fabric ledger operations, confirmation, settlement, or
simulator execution. (The only timing data in the repo are per-run
`exec_duration_s` and image-pull durations in `run_records.jsonl` from the
live 3-node runs — workload timings, not protocol overhead. The 15 s
confirmation timeout and the 3× report deadline are configuration values,
not measurements.) Please state that protocol and ledger overhead were not
experimentally evaluated.

---

## Not implemented / not measured — write these as limitations

Parts that the questions (or earlier drafts) describe or presuppose, which
are **not implemented or not measured** in this repo:

1. **No integration of Student 1's predictors** (resolver, extended runtime
   model, PM100 LightGBM) — Q1 answer A; only linear scaling + generic MLP
   + GPT-4.1/PassMark here.
2. **MLP power model is unevaluated here**: no training set, split, or
   error metrics in this repo (Q28); predicted power is nearly constant
   across nodes and HPC-scale (Q29). Describe as an implemented but
   unevaluated component.
3. **No cache in the live CPU-score path**: the worker calls GPT-4.1 on
   every bid construction (Q30); caching exists only in the fixture builder
   and the orchestrator's validation oracle.
4. **Second-score vs own-bid settlement under identical noise: not run**
   (Q19) — weaken the causal "dampens error" claim.
5. **Single workload family** — no distributions over job types, sizes,
   GPU/memory needs, container sizes, budgets (Q8); `max_budget` implemented
   but never exercised; deadline used only in the noise phase.
6. **Deterministic 60 s arrivals**, not Poisson (Q10); no multi-node
   clusters — each bidder is one machine/provider (Q9).
7. **Strategic coverage is two points each in f and m** (Q24) — a
   representative scenario grid, not broad robustness.
8. **Enforcement is toggled as a bundle** (Q21) — no escrow-only /
   penalties-only / reputation-only attribution.
9. **Trusted telemetry/identities/reports in simulation; Fabric and stake
   checks bypassed in experiments; bid signatures transported but not
   verified** (Q27).
10. **No overhead measurements** of any protocol or ledger step (Q32).
11. **Reference-table citations incomplete**: exact URLs, retrieval dates,
    licences not archived (Q31); PassMark HTML redistribution risk.
12. **No repo DOI / archived snapshot yet; no top-level LICENSE; checkpoint
    gitignored** (Q5, Q7) — all fixable at the submission freeze.
13. **The "within 1.4×" near-Pareto claim was wrong** (Q16) — corrected in
    `TODO_IMPLEMENTATION.md`; use the exact ratios (1.69×/1.43×/1.19×/3.88×).
14. **Stored CIs are normal-approximation** (1.96·s/√n, n=5; τ/k sweep n=3),
    not Student's t (Q14); per-seed raw values are now published for
    recomputation.
15. **Price-mode noise results show negative "regret" with deadline misses**
    (Q18) — present as optimistic-selection artefact, not as beating the
    oracle.
