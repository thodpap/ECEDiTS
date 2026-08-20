# Honest Pricing: Bid Verification & Penalty Mechanism — Design Plan

**Status:** planning (no code yet)
**Scope:** make the prices/bids submitted by nodes *verifiable* and *enforceable*, and
penalize nodes whose realized cost diverges materially from what they advertised.

---

## 1. Problem statement

Today bids are **self-reported** and **payment is settled the moment the auction closes**,
*before* the workload runs. The real cost of a job is only observable *after* execution
(`run_records.jsonl`), and nothing ties the two together.

Concretely, in the current pipeline:

1. `StartAuction` announces `client_cpu`, `client_time`, and opens a 90 s window
   (`server.py:start_auction_timer`).
2. Each node computes its own price locally via `find_price()` and submits a `Bid`
   (`worker.py:main` → `thread_client.submit` → `receiveBid`).
3. At window close, `run_auction()` picks the lowest price (Vickrey: winner **pays the
   runner-up's price**) and **immediately** calls `insert_to_ledger(winner, server, final_price)`
   (`server.py:start_auction_timer.end_auction`).
4. Only *then* does the winner actually run the container and record real telemetry
   (`worker.py:run_workload` → `run_records.jsonl`).

**The gap the user raised:** a node can advertise a price of e.g. `1000` to win, but the
job realistically costs `2000`. Because payment is locked at auction close and never
reconciled against execution, the dishonest/inaccurate quote is never punished and the
client (or the system's economic integrity) absorbs the difference.

> **Mechanism-design framing for the thesis.** A second-price (Vickrey) auction makes
> truthful bidding a dominant strategy *only if the delivered good matches the bid*. Here
> the "good" is a *future execution* whose true cost is revealed only after the fact, so
> the Vickrey truthfulness guarantee does not hold. Adding **post-execution
> reconciliation + slashing** restores incentive-compatibility along the realized-cost
> dimension: under-quoting to win becomes unprofitable in expectation.

---

## 2. Threat model

What a rational/dishonest node can do under the current design:

| # | Attack | Detectable by |
|---|--------|---------------|
| T1 | Report a `total_price` inconsistent with its own declared intermediates (just lowers the number). | L1 — internal consistency |
| T2 | Lie about input constants (claims cheap-electricity location, low PUE, wrong CPU). | L2 — reference plausibility |
| T3 | Lie about `expected_time` (claims an implausibly fast run to shrink energy→price). | L2 — CPU-score scaling check |
| T4 | Honest-looking bid, but **real execution** costs far more (slow hardware, throttling, contention, optimistic power model). | L3 — post-exec reconciliation |
| T5 | Wins, takes payment, **never executes** (or container fails / exits non-zero). | L3 — execution-report timeout / exit code |
| T6 | Executes but **fabricates the telemetry** it reports back (the prover audits itself). | §6 — ground-truth trust (plausibility bounds / audit / attestation) |
| T7 | Sybil / collusion: many fake nodes to shape the runner-up price. | Out of scope here (stake cost + identity); noted in §11 |

**Trust assumption baseline:** nodes are *rational and self-interested* (will deviate if
profitable), the orchestrator and the Fabric ledger are *trusted*, and the reference
tables in `find_price.py` are the *authoritative oracle*. T6 (a winner faking its own
telemetry) is the hardest and is treated explicitly in §6.

---

## 3. Goals / non-goals

**Goals**
- G1: Reject or flag bids that are internally inconsistent or implausible **before** the
  auction resolves (cheap, deterministic).
- G2: Hold payment in **escrow** at auction close instead of paying immediately.
- G3: After execution, **reconcile** the bid against ground-truth telemetry and **settle**:
  release escrow on honesty, penalize on material deviation.
- G4: Make the penalty large enough that under-quoting is **−EV** (negative expected value).
- G5: Keep a **reputation** signal so repeat offenders are throttled/excluded.
- G6: Preserve the existing experiment harness so honest-vs-dishonest behavior can be
  measured for the thesis.

**Non-goals (for v1)**
- Hardware attestation / TEEs (listed as future work in §6).
- Defending against full Sybil/collusion economically (stake raises the cost; full
  defense is out of scope).
- Changing the winner-determination algorithm itself (Vickrey stays; we add a
  verification + settlement layer around it).

---

## 4. Design overview — commit → auction → **escrow** → execute → **verify** → settle

```
          ┌────────────┐   bid (+ stake proof)   ┌──────────────────────────┐
 node ───▶│ submit bid │────────────────────────▶│ L1 internal consistency  │  (pre-auction,
          └────────────┘                          │ L2 reference plausibility│   free, deterministic)
                                                   └────────────┬─────────────┘
                                                                │ accept / flag / reject
                                                                ▼
                                                   ┌──────────────────────────┐
                                                   │  run_auction (Vickrey)   │
                                                   └────────────┬─────────────┘
                                          winner, final_price   │
                                                                ▼
                                                   ┌──────────────────────────┐
                                                   │  ESCROW: lock final_price │  (was: pay immediately)
                                                   │  require winner stake ≥ S │
                                                   └────────────┬─────────────┘
                                                                │
                                            winner executes     ▼
                                                   ┌──────────────────────────┐
                                                   │  run_workload + telemetry │
                                                   │  POST ExecutionReport     │
                                                   └────────────┬─────────────┘
                                                                ▼
                                                   ┌──────────────────────────┐
                                                   │ L3 reconcile realized vs  │
                                                   │ bid (cost / time / energy)│
                                                   └────────────┬─────────────┘
                                                   honest │     │ deviate / no-show
                                                          ▼     ▼
                                           release escrow→node  apply penalty:
                                                                - cap client charge at bid
                                                                - slash stake ∝ deviation
                                                                - refund client, hit reputation
```

**The one structural change that makes everything else possible:** split settlement into
two phases — **escrow at auction close**, **release/slash after verified execution**.

---

## 5. Verification layers

Three layers, cheapest first. L1/L2 run at bid time; L3 runs after execution.

### L1 — Internal consistency (pre-auction, free)

Recompute the `find_price` formula chain **using only the bid's own declared fields** and
require each step to tie out within a small numeric epsilon. This catches T1 (a node that
just lowers `total_price` without making the inputs agree).

```
it_energy_kwh        ?= expected_kW * (expected_time / 3600)
facility_energy_kwh  ?= it_energy_kwh * pue
price                ?= facility_energy_kwh * electricity_price_per_kwh
operational_co2_g    ?= facility_energy_kwh * grid_intensity_gco2_per_kwh
embodied_co2_g       ?= (embodied_kg_total * 1000 / 35040 / 0.5) * (expected_time / 3600)
total_co2_g          ?= operational_co2_g + embodied_co2_g
```

(Constants from `METRICS.md`: `lifetime_h = 4*365*24 = 35040`, `utilization = 0.5`.)
Tolerance: tight (e.g. `rel_err ≤ 1e-3`) — this is pure arithmetic. **Fail ⇒ reject bid.**

### L2 — Reference plausibility (pre-auction, uses the orchestrator's oracle)

The orchestrator owns the *same* reference data as `find_price.py`, so it can validate the
declared **inputs** against the authoritative tables and the time-scaling law. Catches
T2/T3.

```
electricity_price_per_kwh  ?= find_kWH(location)                         (exact lookup)
pue                        ?= PUE_MAP[location]                          (exact lookup)
grid_intensity_gco2/kwh    ?= GRID_INTENSITY_GCO2_PER_KWH[location]      (exact lookup)
embodied_kg_total          ?= CPU_EMBODIED_KGCO2[cpu_model]             (exact lookup)
expected_time              ?= client_time * score(client_cpu)/score(cpu_model)   (±band)
expected_kW                ∈ plausible band for the CPU class           (see note)
```

> **Important observation.** In the *current* model, `predict_power()` uses generic job
> features that do **not** depend on the node's CPU, so the orchestrator can recompute the
> *entire reference bid* from `(cpu_model, location, client_cpu, client_time)` and compare
> field-by-field. That means **L1+L2 together can fully reproduce a node's honest bid**.
> The decentralization (commit `d8c33e2`) exists so a node *can* substitute its **real**
> power/electricity figures — which is exactly the legitimate divergence that only L3 can
> adjudicate. So:
> - **L1+L2** catch *misreporting against the reference model* (deterministic, central recompute).
> - **L3** catches *the reference model being wrong for this node* **and** *non-delivery*.

L2 policy: an exact-lookup mismatch on a constant ⇒ **reject** (no honest reason to differ
from the table in v1). The CPU-score time check uses a band (`±τ_time`) to absorb
benchmark-score noise. Also run **population outlier detection**: flag any bid below a
physical floor or far below the population median (robust z-score / MAD) for extra scrutiny
at settlement — flagged ≠ rejected, but raises the deviation bar.

### L3 — Post-execution reconciliation (after run, ground truth)

After the winner runs the workload, derive the **realized** quantities from
`run_records.jsonl` and compare to the bid.

```
realized_it_kwh        = rapl_energy_kwh            (or marginal_energy_kwh; see caveat)
realized_facility_kwh  = realized_it_kwh * pue      (PUE is facility-level, not in RAPL)
realized_price         = realized_facility_kwh * electricity_price_per_kwh(location)
realized_time          = exec_duration_s

δ_cost = (realized_price - bid_price)   / bid_price
δ_time = (realized_time  - expected_time) / expected_time
```

- `exit_code != 0` or **no report within deadline** ⇒ non-delivery (T5).
- **RAPL caveat (T4/T6):** RAPL energy is `null` on Apple Silicon and on containers without
  `/sys/class/powercap` mounted (see `run_records.jsonl` sample + `METRICS.md` §5). When
  energy is unmeasurable, fall back to **time-based** reconciliation (`δ_time`) plus
  container CPU stats, and mark the settlement `energy_unverified`. This limitation must be
  stated explicitly.

---

## 6. Ground-truth trust (the T6 problem)

L3 compares the bid against telemetry **the winner itself reports** — the prover audits
itself. Options, in increasing strength / cost:

1. **Honest-but-verified + plausibility bounds (recommended for v1).** Accept the winner's
   `run_record`, but bound it physically: the workload image is fixed and effectively
   deterministic (`pkrimitsas/knapsack-solver`), so a reference run yields expected ranges
   for `exec_duration_s`, `cpu_total_ns`, and energy per CPU class. A report outside the
   plausible envelope is itself a violation. Cheap; good enough to demonstrate the
   mechanism in the thesis.
2. **Random audit / re-execution.** With probability `p`, a trusted auditor node re-runs
   the same workload and compares. Raises the cost of fabrication to `1/p`. Medium cost.
3. **Trusted execution / attestation (future work).** TEE or signed RAPL counters remove
   the self-report trust entirely. Out of scope for v1; cite as future work alongside the
   `METRICS.md` Kepler/Scaphandre references.

**Recommendation:** v1 = option 1, with option 2 sketched as an extension and option 3
named as future work.

---

## 7. Economic mechanism

### 7.1 Stake / collateral
- Every node posts a **stake** `S` on the ledger before it may win (a reserved
  `stake:<ip>` balance). Bids from under-staked nodes are rejected at L2.
- `S` must cover the worst-case penalty for one job: `S ≥ slash_cap` (§7.3).

### 7.2 Escrow (replaces immediate payment)
- At auction close, move `final_price` from the client into `escrow:<workload_id>` instead
  of paying the winner (`insert_to_ledger` is repurposed/extended).
- Escrow is released by the **settlement** step (§8), never by the auction itself.

### 7.3 Deviation → penalty function
Let `τ` be the tolerance band that absorbs *legitimate* estimation error (MLP power error,
DVFS, grid/PUE drift). Use the **cost** deviation `δ_cost` (fall back to `δ_time` when
energy is unverified).

```
if δ ≤ τ:                      # honest / within tolerance
    pay node      = final_price            # release full escrow
    slash         = 0
elif δ > τ:                    # under-quoted: realized materially exceeds bid
    pay node      = min(final_price, bid_price)        # never reward the under-quote
    overage       = (realized_price - bid_price)
    slash         = min( k * (δ - τ) * bid_price , slash_cap )   # from stake:<ip>
    refund_client = min(slash, overage)                # compensate the client first
    burn/treasury = slash - refund_client              # residual penalty
elif non-delivery (T5):        # no report / exit_code != 0 / past deadline
    pay node      = 0
    refund_client = final_price                        # full escrow back to client
    slash         = slash_cap                          # maximum penalty
    re-auction or mark workload failed
```

- `k` = slash steepness; `slash_cap` = per-job ceiling (= `S` minimum).
- **Over-quoting** (`realized ≪ bid`, `δ` very negative): not harmful to the client under
  second-price settlement, but it is an *accuracy* signal — record it for reputation, no
  slash in v1. (A node that systematically over-quotes loses auctions anyway.)

### 7.4 Reputation
- Maintain `reputation:<ip>` = EWMA of `|δ|` over the node's history.
- Use it two ways: (a) require larger stake / exclude nodes above a bad-reputation
  threshold; (b) optionally widen the verification scrutiny (lower outlier threshold) for
  low-reputation nodes. Keep the **auction ranking itself unchanged** in v1 to preserve
  the clean Vickrey comparison for the thesis (reputation gates *eligibility*, not price).

### 7.5 Ledger modeling (Fabric)
The existing chaincode (`example_cc`) is a simple balance store with
`invoke(sender, receiver, amount)` and `query(addr)` (see `server.py:initiate_fabric`/
`insert_to_ledger`, `verifyPayment.py`). Two implementation tiers:

- **Tier A (minimal, recommended first):** model escrow/stake/treasury as **reserved
  accounts** (`escrow:<wid>`, `stake:<ip>`, `treasury`) and implement deposit/release/slash
  purely as transfers via the existing `invoke` primitive. No chaincode rewrite.
- **Tier B (proper):** extend chaincode with first-class `lock`, `release`, `slash`,
  `stake`, `unstake` methods + bid signatures, so settlement is enforced on-ledger rather
  than orchestrated off-ledger. Larger change; better integrity story for the thesis.

---

## 8. Settlement state machine

```
        ┌──────────┐  bid passes L1+L2 & node staked
        │  BIDDING │──────────────────────────────────┐
        └──────────┘                                   ▼
                                              ┌──────────────────┐
                                              │  AUCTION_CLOSED  │  winner, final_price
                                              └────────┬─────────┘
                                                       │ lock final_price → escrow
                                                       ▼
                                              ┌──────────────────┐  deadline timer starts
                                              │     ESCROWED     │
                                              └────────┬─────────┘
                            ExecutionReport arrives    │            deadline expires
                          ┌────────────────────────────┴───────────────┐
                          ▼                                             ▼
                 ┌──────────────────┐                          ┌──────────────────┐
                 │   RECONCILING    │                          │   NON_DELIVERY   │
                 └───────┬──────────┘                          └────────┬─────────┘
              δ ≤ τ │    │ δ > τ                                        │
                    ▼    ▼                                              ▼
            ┌──────────┐ ┌──────────────┐                       ┌──────────────┐
            │ SETTLED_ │ │  SETTLED_    │                       │  REFUNDED +  │
            │ HONEST   │ │  PENALIZED   │                       │   SLASHED    │
            └──────────┘ └──────────────┘                       └──────────────┘
```

Persist the state + every intermediate (bid, run_record, δ, payouts) to MongoDB alongside
the existing auction record so the thesis dataset captures the full settlement.

---

## 9. Protocol & data-model changes (`test.proto`)

New / changed messages and RPCs (regenerate stubs with the `protoc` command in
`api/notes.md` Step 2):

- `Bid`: add `node_id` / `pubkey`, optional `bid_signature`, and `stake_proof` (or check
  stake server-side by `server.address`).
- New `ExecutionReport` message: `workload_id`, `address`, `exec_duration_s`, `exit_code`,
  `rapl_energy_kwh` (nullable), `marginal_energy_kwh` (nullable), `cpu_total_ns`,
  `online_cpus`, plus a signature. (Mirrors the `run_records.jsonl` schema.)
- New RPC `SubmitExecutionReport(ExecutionReport) returns (SettlementResult)` — the winner
  calls this after `run_workload`.
- New `SettlementResult` message: `state`, `paid_to_node`, `refund_client`, `slash`,
  `delta_cost`, `delta_time`, `reputation`.
- Optionally `GetSettlement(WorkloadRequest)` for the client/UI.

FastAPI surface (`api/api.py`): add `/submitExecutionReport/...` and `/settlement/{wid}`;
extend `/submitBids` validation responses to report L1/L2 rejection reasons.

---

## 10. Component-by-component change list

| File | Change |
|------|--------|
| `api/test.proto` | Add `ExecutionReport`, `SettlementResult`, `SubmitExecutionReport` RPC, stake/sig fields on `Bid`; regen `*_pb2*`. |
| `api/resources1.py` | New `verify_bid_consistency()` (L1), `verify_bid_plausibility()` (L2, reuses `find_price` tables), `detect_outliers()`, `reconcile(bid, report)` (L3), `penalty(δ)`. Keep `determine_winner*` unchanged. |
| `api/server.py` | In `receiveBid`: run L1+L2, reject/flag, check stake. In `end_auction`: **escrow instead of pay**, start deadline timer. New `SubmitExecutionReport` handler → `reconcile` → ledger settlement. Persist settlement to Mongo. |
| `api/startAuction_client.py` / `thread_client.py` | Plumb stake/signature; add an execution-report client call. |
| `test/fixtures/worker/worker.py` | After `run_workload`, build an `ExecutionReport` from the run record and POST it to the orchestrator. |
| `api/find_price.py` | No formula change; the orchestrator imports its tables (`find_kWH`, `PUE_MAP`, `GRID_INTENSITY…`, `CPU_EMBODIED_KGCO2`, `find_cpu_score`/`cpu_scores_cache.json`) as the L2 oracle. |
| chaincode (`example_cc`) | Tier A: reserved accounts via existing `invoke`. Tier B: add `lock/release/slash/stake` methods. |
| `api/verifyPayment.py` / `view_balances.sh` | Extend to also show `escrow:*`, `stake:*`, `treasury`. |

---

## 11. Parameters & defaults (to tune in experiments)

| Param | Meaning | Starting value |
|-------|---------|----------------|
| `τ` (tolerance) | Allowed deviation before penalty | 0.15–0.20 (15–20%) |
| `k` (slash steepness) | Penalty per unit deviation above τ | 1.0 × bid (tune for −EV) |
| `slash_cap` | Max penalty per job | = required stake `S` |
| `S` (stake) | Collateral required to bid | ≥ `slash_cap` |
| `τ_time` | Band on the CPU-score time check (L2) | 0.10 |
| `L1_eps` | Arithmetic consistency epsilon | 1e-3 |
| `deadline` | Max time to submit ExecutionReport | e.g. 3× `expected_time` |
| outlier z | MAD z-score to flag a price | 3.5 |

**−EV condition to satisfy when tuning:** for any under-quote that wins,
`E[gain from winning] < E[slash]`. Since the winner is paid at most `bid_price` on
deviation and slashed `k·(δ−τ)·bid_price`, choose `k`, `τ`, `S` so that a node minimizing
true cost prefers to bid truthfully.

---

## 12. Evaluation plan (thesis)

Reuse the existing 50-node fixture harness (`build_bid_fixture.py`, `nodes_50.json`,
`run_experiment.py`, `run_algorithm_experiment.py`):

1. **Baseline (all honest):** confirm L1/L2 accept every honest bid and settlement always
   lands in `SETTLED_HONEST` (regression that the mechanism is non-intrusive).
2. **Inject dishonest nodes:** a fraction `f` of nodes under-quote by factor `m` (e.g.
   bid = 0.5 × true). Measure: detection rate at L1/L2 vs L3, client overpayment with/without
   the mechanism, total slash, and whether dishonest nodes are net-negative.
3. **Sweep `τ`, `k`, `S`:** show the −EV frontier where under-quoting stops paying.
4. **Non-delivery:** winners that never report; show full refund + max slash + re-auction.
5. **RAPL-unavailable nodes (Apple Silicon):** show the time-based fallback and label
   `energy_unverified` runs.

Metrics to report: detection precision/recall per layer, client cost delta, node ROI for
honest vs dishonest strategies, and settlement-state distribution.

---

## 13. Phased roadmap

- **Phase 0 — verification only (no money moves):** implement L1+L2 in `receiveBid`,
  log accept/flag/reject. Zero risk, immediately demonstrable. *(start here)*
- **Phase 1 — escrow:** split settlement; lock `final_price` at close, release on a stub
  execution report. Proves the two-phase flow end-to-end (Tier A ledger accounts).
- **Phase 2 — L3 reconciliation + penalties:** wire `ExecutionReport` from `worker.py`,
  implement `reconcile` + `penalty`, slash from stake, refund client.
- **Phase 3 — reputation + outlier detection + tuning experiments** (§12).
- **Phase 4 (optional) — Tier B chaincode, signatures, random audit** (§6 option 2).

---

## 14. Open decisions (need a call before Phase 1)

1. **Payment semantics on deviation:** cap the client at `bid_price` and slash the node
   (recommended), **or** bill the client the *realized* cost up to a ceiling? The former
   protects the client; the latter is closer to "pay for what you use."
2. **Ground-truth trust (§6):** v1 = self-report + plausibility bounds (recommended), or
   invest in random re-execution audits now?
3. **Ledger tier (§7.5):** Tier A reserved-accounts (fast) vs Tier B chaincode methods
   (stronger integrity) for v1.
4. **Reputation's role:** eligibility gate only (recommended, keeps Vickrey clean) vs
   folding reputation into the auction ranking.
5. **`expected_kW` strictness in L2:** since the current MLP ignores CPU model, do we hard-
   require the recomputed value (reject on mismatch) or only band-check it (to stay
   forward-compatible with a future CPU-aware power model)?
```
