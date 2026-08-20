# Time-Aware Auctions & Centralized Waiting-Time Tracking

**Status:** implemented and verified (offline); live-stack smoke run pending
**Scope:** four additions to the auction system: (1) execution *time* as a
first-class auction objective, (2) a centralized per-node waiting-time
registry in the orchestrator, (3) experiments that start from a *warm* state
with nodes already mid-execution, and (4) a client-specified maximum waiting
time that rules out overloaded nodes.

---

## 1. Time as an auction mode

A client submitting a workload can now request that the **execution time be
minimal** and have the winner determined by that objective — exactly parallel
to the existing `price` and `co2` modes.

`resources1.py` accepts `mode="time"` alongside `price` / `co2` / `hybrid`:

- Bids are ranked by **`waiting_time_s + expected_time`**, i.e. by
  *time-to-completion*, not raw execution speed. A fast node that is busy for
  another hour does **not** beat a slower node that is idle right now.
- Settlement remains **Vickrey (second-price)**: the winner pays the
  *monetary* price of the runner-up in the time ranking. The objective changes
  *who wins*, not *how payment is settled*.
- `AuctionResult` now carries `winner_expected_time` and
  `winner_waiting_time`, so every downstream consumer (MongoDB documents, the
  `/history` API, both experiment harnesses) can report them.

Requesting it from the API:

```
GET /startAuction/{workload_id}?cpu_name=...&time=...&ip=...&auction_mode=time
```

## 2. Centralized waiting-time registry

If a node is executing a workload, the system now knows the **estimated time
remaining** until it finishes. This state is kept **centrally**: the
orchestrator (`server.py`) is the single authority, via

```
node_schedule = { ip → { workload_id, start_ts, estimated_end_ts } }
```

Key properties:

- **Registration on award.** When an auction settles, the winner is registered
  busy until `now + waiting + expected_time`. A winner that is still busy
  queues the new workload behind its current one, and the registry reflects
  the *combined* horizon.
- **Orchestrator-stamped, never self-reported.** At auction close the
  orchestrator stamps each bid's `waiting_time_s` from its own registry.
  Bidders cannot claim to be idle to win — the field is overwritten
  server-side. (This matters for the incentive-compatibility story: waiting
  time is *observed* by the mechanism, not *declared* by the agent.)
- **Completion reporting + lazy expiry.** After the winner's container
  finishes, the worker calls `/workloadComplete/{workload_id}?ip=...` and the
  entry is cleared. If that report never arrives (crash, network partition),
  the entry **lazily expires** once its estimate elapses, so no node is
  permanently blacklisted by a stale entry.
- **Progress is derivable.** Each entry yields both the remaining seconds and
  the completion percentage of the in-flight workload.

New API surface (FastAPI shim → gRPC RPCs, helpers in `waiting_client.py`):

| Endpoint | Purpose |
| --- | --- |
| `GET /waitingTime/{ip}` | Remaining seconds + completion % for one node |
| `GET /waitingTimes` | All nodes currently tracked as busy |
| `GET /workloadComplete/{workload_id}?ip=` | Winner reports its workload finished |
| `GET /seedBusy/{ip}?total_duration_s=&completion_pct=` | Experiment helper: mark a node mid-execution |
| `GET /resetSchedule` | Experiment helper: wipe the registry |

Corresponding gRPC RPCs were added to `test.proto` (`GetNodeWaitingTime`,
`ListNodeWaitingTimes`, `ReportWorkloadComplete`, `SeedNodeSchedule`,
`ResetNodeSchedule`) and the stubs regenerated.

## 3. Experiments start with nodes mid-execution

Both harnesses now open on a **warm system**, not an artificial all-idle one.

**Offline** (`run_algorithm_experiment.py`) — the statistical comparison of
winner-determination algorithms now simulates a timeline:

- Auctions arrive every `--interval` simulated seconds (default 60 s).
- At t = 0, a `--busy-frac` fraction of the fleet (default 0.3) is **already
  executing workloads at various completion percentages** (uniform 5–95 %
  done), so waiting times are non-trivial from round 0.
- Each algorithm maintains **its own schedule**: its past winners stay busy
  for `waiting + execution`. All algorithms are seeded from the *identical*
  warm state and see *identical* per-round price/CO₂/time jitter draws, so the
  comparison stays fair — schedules diverge only as a consequence of each
  algorithm's own decisions, which is precisely what is being measured.

**Live** (`run_experiment.py`) — before every mode's auction the registry is
reset and re-seeded through `/seedBusy` with a fixed RNG seed, so all four
modes (`price`, `co2`, `hybrid`, `time`) start from the same warm state and
remain comparable.

## 4. Client-specified maximum waiting time

The client can bound how long the workload may wait before it **starts
executing**, ruling out nodes that still have a long way to go on their
current job:

```
GET /startAuction/{workload_id}?...&max_waiting_time=300
```

- Semantics: seconds; `<= 0` disables the constraint (the default, so all
  existing callers are unaffected).
- It is a **hard filter applied in `determine_winner` before any strategy
  runs**: nodes whose stamped `waiting_time_s` exceeds the bound are
  ineligible under *every* mode (price/co2/time/hybrid) and *every* method
  (our auction, round robin). A constraint is a constraint regardless of the
  objective.
- If the filter eliminates every bidder, the auction returns a clean
  *"No eligible bids"* result rather than a spurious winner.
- The constraint and the stamped waiting times are persisted end-to-end:
  proto messages, MongoDB documents, and the `/history` endpoint all carry
  `max_waiting_time`, per-bid `waiting_time_s`, and the winner's
  waiting/execution split.

## Verification

- **26/26 unit checks pass**, covering: time-mode ranking, Vickrey settlement
  under the time objective, the inclusive filter boundary
  (`waiting == max_wait` is still eligible), the all-filtered and no-bids
  cases, round-robin filtering, and the orchestrator registry methods
  (register / seed / list / complete / workload-id-mismatch / lazy-expiry /
  reset) exercised directly on the servicer.
- **Offline experiment runs clean in all configurations**, e.g.:
  - *Time mode* (500 nodes, 200 rounds, warm start, `--max-wait 300`): our
    auction completes workloads in **188.7 s** on average vs round robin's
    **2329.8 s** — **12.3× faster** to completion.
  - *Tight constraint* (12-node fleet, 90 % pre-busy, 30 s max-wait):
    **47/50 rounds correctly end with no eligible winner** — the filter works
    as a hard constraint.
  - *Price mode with `--max-wait 120`*: mean winner waiting drops
    **186.7 s → 18.8 s** at nearly identical cost (0.00875 → 0.00916 $/run) —
    the constraint trades a negligible amount of cost for bounded latency.
- **API compatibility:** the FastAPI app imports with all 5 new routes; old
  callers (`test_api.sh`, existing curl forms) keep working because the new
  parameters default sensibly.

## Design notes & open items

- **Ranking vs. constraint.** In `price`/`co2` modes the *ranking* still
  ignores waiting time — only the filter uses it. Without a
  `max_waiting_time`, a consistently-cheapest node can therefore accumulate a
  queue across consecutive auctions. This is intentional: bounding that queue
  is exactly the client's `max_waiting_time` knob, and folding waiting into
  the price/CO₂ objectives would silently change what those objectives mean.
- **Pending:** the live end-to-end path (Fabric network + MongoDB + Docker
  workers) was not executed in the development environment; a smoke run of
  `server.py` + `api.py` + `run_experiment.py` on the full stack is the
  remaining validation step.
