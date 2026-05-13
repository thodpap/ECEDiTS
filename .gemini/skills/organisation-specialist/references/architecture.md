# ECEDiTS System Architecture

The ECEDiTS (Edge-Cloud Energy-aware Distributed Task Scheduling) system is composed of several key components working together to facilitate an energy-efficient task auctioning and execution environment.

## 1. Global Orchestrator
- **Role**: Central coordinator for all auctions.
- **Key Files**: `global_orchestrator_setup/server.py`, `global_orchestrator_setup/api.py`.
- **Functions**:
    - **`StartAuction`**: Initiates a new auction, publishes to Hyperledger Fabric, and triggers local orchestrators.
    - **`receiveBid`**: Collects bids from local orchestrators.
    - **Auction Logic**: Implements a Second-Price (Vickrey) auction where the lowest bidder wins but pays the price of the second-lowest bidder.
- **Databases**:
    - **MySQL (`auctionDB`)**: Stores auctions, bids, registered clusters, and logs.
    - **Hyperledger Fabric**: Decentralized ledger for workloads and payments.

## 2. Local Orchestrator (GPU/CPU)
- **Role**: Manages a specific cluster of workers and participates in auctions on their behalf.
- **Key Files**: `gpu_cluster_setup/local_orchestrator.py`, `cpu_cluster_setup/local_orchestrator.py`.
- **Functions**:
    - **Cluster Registration**: Registers with the Global Orchestrator upon startup.
    - **Bidding Trigger**: Receives triggers from the Global Orchestrator and evaluates its workers.
    - **Bid Calculation (`find_price.py`)**: Uses benchmark scores (from LLM/Ollama) and power prediction (ML model) to calculate a competitive bid.
- **Databases**:
    - **MySQL (`localOrchestratorDB`)**: Stores task logs and telemetry.

## 3. Worker (GPU/CPU)
- **Role**: Executes the actual workloads.
- **Key Files**: `gpu_cluster_setup/worker.py`, `cpu_cluster_setup/worker.py`.
- **Functions**:
    - **Workload Execution**: Runs Docker containers with specific resource requirements.
    - **Monitoring**: Collects real-time telemetry (power, temperature, utilization) during execution.
    - **Status Reporting**: Informs the local orchestrator of its availability.

## 4. Communication Patterns
- **gRPC**: Used for cluster registration and primary auction management between Local and Global orchestrators.
- **FastAPI (REST)**: Used for telemetry collection, logging, and as a facade for external clients.
- **Docker SDK**: Used by workers to manage workload containers.
- **Hyperledger Fabric SDK**: Used for ledger interactions.
