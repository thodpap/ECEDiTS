# Global Orchestrator: The Decentralized Marketplace

The Global Orchestrator serves as the authoritative coordinator and primary entry point for the ECEDiTS ecosystem. It bridges the gap between high-level client workload requests and the distributed execution capacity of specialized clusters.

## Architectural Rationale

### Consolidated Service Model
Unlike traditional microservices that separate gRPC and REST, the Orchestrator runs both in a single process container. This decision minimizes internal networking latency and simplifies state sharing between the auction logic (gRPC) and the external client interface (FastAPI).

### Transition to CSV-based Persistence (`csv_db.py`)
The system utilizes a custom CSV-based persistence layer (`csv_db.py`) to manage auction records and telemetry. This provides a lightweight, zero-dependency storage solution that maintains the necessary state for the auction process.
- **Simplicity:** No external database server required.
- **Transparency:** Data is stored in human-readable CSV format, facilitating easy auditing and debugging.

## System Components

### 1. The Auction Engine (gRPC)
The "Heart" of the system. It handles:
- **Workload Registration:** Validates incoming resource requirements (CPU vs. GPU).
- **Synchronous Bidding:** Manages a time-locked auction window where local clusters compete based on price and resource availability.
- **Winner Selection:** Implements a Second-Price (Vickrey) or competitive bidding model (via `resources1.py`) to ensure fair market pricing.

### 2. The API Gateway (FastAPI)
Provides the public-facing interface for:
- **Client Submission:** Initiating new workloads and querying global history.
- **Real-time Status:** Monitoring active auctions and cluster participation.
- **Blockchain Settlement:** Triggering the payment flow once an auction is finalized.

### 3. Hyperledger Fabric Integration
The Orchestrator acts as the "Chaincode Manager." It doesn't just record data; it orchestrates the ledger state by:
- Installing and upgrading chaincode logic across the network.
- Executing `invoke` transactions for winner payments, ensuring the marketplace is backed by a distributed, immutable ledger.

## Data Flow Analysis

1. **Submission:** Client hits `/startAuction`. The Orchestrator creates an `auctions` record with `status=active`.
2. **Competition:** Local clusters call `receiveBid` via gRPC. Each bid is validated against the workload's required resource type (CPU/GPU) and stored in the `bids` table.
3. **Resolution:** Upon timeout or full-node response, `_finalize_auction_locked` runs. The winner is selected, and a blockchain transaction is initiated.
4. **Finalization:** The `auctions` record is updated to `completed` with the final settlement price.

## Deployment & Persistence

The setup is designed for zero-configuration persistence. By using the `./db_data` directory for CSV storage, the container can be destroyed and recreated while maintaining the historical record of the marketplace.
