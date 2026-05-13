# ECEDiTS Auction and Bidding Workflow

This document describes the end-to-end process of a workload submission and its subsequent execution.

## Phase 1: Workload Initiation
1. A client submits a workload request to the Global Orchestrator via the REST API (`api.py:start_auction`).
2. The Global Orchestrator calls `StartAuction` (gRPC), which:
    - Generates a `workload_id`.
    - Publishes the workload to the Hyperledger Fabric ledger.
    - Creates an 'active' auction entry in the local MySQL database.
    - Identifies relevant clusters (CPU or GPU) based on the workload requirements.

## Phase 2: Bidding Trigger
1. The Global Orchestrator sends an HTTP POST request to `/trigger_bidding/{workload_id}` for each relevant Local Orchestrator.
2. The Local Orchestrator receives the trigger and starts the `perform_bidding` background task.

## Phase 3: Local Bid Calculation
1. The Local Orchestrator fetches workload details from the blockchain (or REST fallback).
2. It verifies the workload type matches its cluster type.
3. It pings its local workers (`/status`) to find free ones.
4. For each free worker, it calculates a bid using `find_price`:
    - **Benchmark Scoring**: Resolves the benchmark score for the worker's hardware using `ollama` (LLM) if not cached.
    - **Execution Time Estimation**: Estimates how long the workload will take relative to the client's reference hardware.
    - **Power Prediction**: Uses a PyTorch model to predict energy consumption.
    - **Price Calculation**: `Total Price = Estimated Time * Electricity Price (Location) * Predicted Power`.
5. The Local Orchestrator selects the lowest (best) bid from its workers.

## Phase 4: Bid Submission
1. The Local Orchestrator records its bid on the blockchain.
2. It submits the bid to the Global Orchestrator via gRPC (`receiveBid`).

## Phase 5: Auction Finalization
1. The Global Orchestrator waits for bids until the `AUCTION_DURATION_SECONDS` (default 45s) is reached or all expected bids arrive.
2. It runs the Vickrey auction logic:
    - Sorts all received bids.
    - The lowest bidder is the **Winner**.
    - The **Final Price** is the price of the **second-lowest bid**.
3. It records the winner and final price on the blockchain and MySQL.
4. It triggers a payment transfer on the ledger from the client to the winner.

## Phase 6: Task Execution
1. The Local Orchestrator of the winning cluster receives the auction result.
2. It dispatches the workload to the selected worker via `/run_workload/{workload_id}`.
3. The worker starts a Docker container and monitors telemetry.
4. Telemetry is reported back to the local and global orchestrators for logging and future predictions.
