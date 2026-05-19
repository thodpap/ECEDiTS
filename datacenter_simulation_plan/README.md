# ECEDiTS: Multi-Company Datacenter Simulation System

This project simulates a decentralized energy-aware ecosystem where multiple companies (CPU/GPU Datacenters) compete for computational jobs via a Blockchain-based auction.

## 🏗️ Refined System Architecture

The system uses a hierarchical orchestration model:

1.  **Global Orchestrator (The "Marketplace"):** Manages the blockchain interface, announces job auctions, and finalizes settlements.
2.  **Local Orchestrator (Company Nodes):** Each datacenter has its own "Small Orchestrator" that represents the company's interests (bidding, power prediction, local resource management).

<!-- MERMAID_SOURCE_START
graph TD
    subgraph "Blockchain Network (Fabric)"
        Ledger[(Shared Ledger)]
        CC[Auction & Settlement Chaincode]
    end

    subgraph "Global Domain"
        Global_Orch[Global Orchestrator]
        Dashboard[React Dashboard]
    end

    subgraph "Company Node (CPU/GPU Cluster)"
        Local_Orch[Local Orchestrator]
        Workers[Docker Workers]
        ML_Models[Power ML Models]
    end

    Global_Orch -- "1. gRPC: Post Auction" --> CC
    Dashboard -- "2. REST: Fetch Status" --> Global_Orch
    
    CC -- "3. Event: New Auction" --> Local_Orch
    Local_Orch -- "4. Inference" --> ML_Models
    Local_Orch -- "5. gRPC: Submit Bid" --> CC
    
    CC -- "6. Event: Contract Award" --> Local_Orch
    Local_Orch -- "7. REST: Dispatch" --> Workers
    Workers -- "8. Telemetry" --> Local_Orch
    Local_Orch -- "9. REST: Log Telemetry" --> Global_Orch
MERMAID_SOURCE_END -->
![Architecture Diagram](images/architecture_diagram.png)

## ❓ Why Blockchain and Auctions?

### 1. The Goal of Blockchain (Ο Στόχος του Blockchain)
In this system, Blockchain acts as the **Trust Layer**.
*   **Immutability:** Once a company reports its power consumption, it cannot be changed. This prevents "bill padding."
*   **Transparency:** All participants can see the job requirements and the winning criteria.
*   **Smart Contracts:** They automatically handle payments or penalties based on predefined rules.

### 2. The Goal of an Auction (Ο Στόχος της Δημοπρασίας)
The auction is the **Optimization Layer**.
*   **Efficient Allocation:** Instead of the user picking a datacenter manually, the datacenters compete.
*   **Dynamic Matching:** It ensures the most suitable hardware (GPU for AI, CPU for general tasks) is selected based on the lowest "Energy Cost" or "Financial Cost."

## 📋 Components Description

### Global Orchestrator
- Interface for users and the dashboard.
- Manages gRPC/REST services and blockchain integration.
- Hosts the centralized logging and telemetry aggregator.

### Local Orchestrator (Company Node)
- **Intelligence:** Decides whether to bid using local ML models.
- **Privacy:** Keeps internal cluster state private (only the bid is public).
- **Execution:** Dispatches jobs to Docker workers and monitors real-time telemetry.

## 💰 Business Model & Monetization

To "gain money" as the platform owner (The Marketplace Operator), you act as the middleman between users who need compute and companies who provide it.

### How you make money:
1.  **Transaction Fees (Gas Fees):** Charge a small fee for every Job Request or Auction closure.
2.  **Commission (The "Cut"):** Take a percentage (e.g., 2-5%) of the total cost paid by the user.
3.  **Hosting Fees:** Provide managed Peer nodes for companies that don't want to maintain their own infrastructure.

---

## 🛠️ Updated Roadmap (Renewed 2026)

### Phase 1: Infrastructure Hardening
- [x] Implement gRPC/REST hybrid Orchestrators.
- [x] Basic Fabric network setup and chaincode.
- [ ] Transition from `CsvDb` to robust persistence (MySQL/PostgreSQL).
- [ ] Implement standardized health checks and gRPC retry logic.

### Phase 2: Advanced Visualization
- [x] Basic React Dashboard prototype.
- [ ] Real-time cluster status monitoring (UP/DOWN/BUSY).
- [ ] Live "Auction Stream" view showing incoming bids.
- [ ] Integration of telemetry charts (Watts vs. Time) for active jobs.

### Phase 3: Operational Stability & Testing
- [ ] Automated end-to-end integration tests for the full auction loop.
- [ ] Graceful failure handling (Cluster disconnects, Worker timeouts).
- [ ] "Re-auction" logic if the winner fails to execute.

### Phase 4: Benchmarking & Accuracy
- [ ] Compare `expected_watts` (bid) vs `actual_watts` (telemetry).
- [ ] Implement "Reliability Scores" for companies based on prediction accuracy.
- [ ] Add penalty logic to chaincode for large prediction deviations.

---

## 🛠️ Getting Started

1. **Prerequisites:** 
   - Docker & Docker Compose
   - Hyperledger Fabric Binaries
   - Python 3.10+ (for simulators)

2. **Network Start:**
   ```bash
   cd transactions/fabric-samples/test-network
   ./network.sh up createChannel -c dc-channel -ca
   ```

---

## 🎨 Updating Diagrams

If you modify the system architecture, you can update the diagram by editing the Mermaid source code within the HTML comments in this README and then running:

```bash
python3 render_mermaid.py
```

The script will automatically re-render the images locally using `mermaid-cli` (via `npx`), ensuring your data stays private on your machine.
