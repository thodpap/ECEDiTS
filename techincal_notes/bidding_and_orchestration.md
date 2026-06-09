# Scheduling Bidding and Orchestration

This document outlines the distributed orchestration model and bidding mechanism implemented in the ECEDiTS system.

---

## 1. Decentralized Bidding & Pricing Model
ECEDiTS operates as a decentralized, market-driven scheduler where client nodes bid to execute incoming transactions. Bidding relies on a **Vickrey Auction (Second-Price Sealed-Bid Auction)**:
1. **Sealed Bids:** Each available worker computes its optimal execution cost based on its hardware specifications, current system load, and predicted power consumption. The worker submits a private bid to the orchestrator.
2. **Transaction Dispatch:** The orchestrator dispatches the transaction to the worker with the lowest bid.
3. **Pricing Rule:** The winner is paid the price of the *second-lowest bid* (the Vickrey price). This bidding structure incentivizes workers to bid their true operating costs honestly, preventing price manipulation and strategic game-theoretic bidding.

---

## 2. Bypassing the Blockchain for Low Latency
Initial design proposals suggested deploying a decentralized ledger (blockchain smart contracts) to record every transaction bid, dispatch event, and payout log:
- **The Issue:** Blockchain consensus algorithms (even fast Proof-of-Stake or private Hyperledger setups) introduce latency round-trips (RTT) ranging from 500ms to several seconds. High-throughput distributed schedulers processing hundreds of transactions per second cannot tolerate block validation delays.
- **The Solution:** The active bidding engine runs out-of-band (off-chain) directly between the local orchestrator and the workers. Bids are compiled, sorted, and awarded locally via lightweight gRPC endpoints under **10ms**, bypassing the blockchain during transaction dispatch.

---

## 3. Shifting from MongoDB/MySQL to CSV Persistence
Similarly, traditional databases (MongoDB/MySQL) were initially used to maintain logs of bidding history, worker telemetry, and transaction statuses:
- **The Overhead:** Transaction lock contentions, connection pooling overheads, and database query optimizations added latency and deployment complexity, especially on low-resource edge workers.
- **The CSV Pivot:** We refactored persistence to use structured, flat **CSV files**. Logging to CSV matches high-performance logging streams. It requires no daemon processes, minimizes CPU context switching, and simplifies telemetry analysis for research and plotting (e.g., direct imports into pandas).
