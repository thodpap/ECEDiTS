# ECEDiTS: Multi-Company Datacenter Simulation System

This project simulates a decentralized energy-aware ecosystem where multiple companies (CPU/GPU Datacenters) compete for computational jobs via a Blockchain-based auction.

## 🏗️ Refined System Architecture

The system uses a hierarchical orchestration model:

1.  **Global Orchestrator (The "Marketplace"):** Manages the blockchain interface, announces job auctions, and finalizes settlements.
2.  **Local Orchestrator (Company Nodes):** Each datacenter has its own "Small Orchestrator" that represents the company's interests (bidding, power prediction, local resource management).

<!-- MERMAID_SOURCE_START
graph TD
    subgraph "Blockchain Network"
        Ledger[(Shared Ledger)]
        CC[Auction & Settlement Chaincode]
    end

    subgraph "User Domain"
        Global_Orch[Global Orchestrator]
    end

    subgraph "Company A (CPU DC)"
        Local_Orch_A[Local Orchestrator]
        CPU_Predict[CPU ML Models]
    end

    subgraph "Company B (GPU DC)"
        Local_Orch_B[Local Orchestrator]
        GPU_Predict[GPU ML Models]
    end

    Global_Orch -- "1. Post Job Auction" --> CC
    CC -- "2. Notify" --> Local_Orch_A
    CC -- "2. Notify" --> Local_Orch_B

    Local_Orch_A -- "3. Estimate Power/Cost" --> CPU_Predict
    Local_Orch_B -- "3. Estimate Power/Cost" --> GPU_Predict

    Local_Orch_A -- "4. Submit Bid" --> CC
    Local_Orch_B -- "4. Submit Bid" --> CC

    CC -- "5. Award Contract" --> Global_Orch
    CC -- "5. Award Contract" --> Winning_Node[Winning Local Node]
MERMAID_SOURCE_END -->
![Architecture Diagram](images/architecture_diagram.png)

## ❓ Why Blockchain and Auctions?

### 1. The Goal of Blockchain (Ο Στόχος του Blockchain)
In this system, Blockchain acts as the **Trust Layer**.
*   **Immutability:** Once a company reports its power consumption, it cannot be changed. This prevents "bill padding."
*   **Transparency:** All participants can see the job requirements and the winning criteria.
*   **Smart Contracts:** They automatically handle payments or penalties based on predefined rules (e.g., if the actual power exceeds the bid by 20%, a penalty is applied).

### 2. The Goal of an Auction (Ο Στόχος της Δημοπρασίας)
The auction is the **Optimization Layer**.
*   **Efficient Allocation:** Instead of the user picking a datacenter manually, the datacenters compete.
*   **Price/Power Discovery:** Companies bid based on their current load and efficiency. If a CPU cluster is idle, it might bid lower to win the job.
*   **Dynamic Matching:** It ensures the most suitable hardware (GPU for AI, CPU for general tasks) is selected based on the lowest "Energy Cost" or "Financial Cost."

## 📋 Components Description

### Global Orchestrator
- Interface for users to submit jobs.
- Monitors the Blockchain for auction closures.
- Triggers payment release once a job is verified.

### Local Orchestrator (Company Node)
- **Intelligence:** Decides whether to bid on a job.
- **Privacy:** Keeps the internal cluster state private (only the bid is public).
- **Execution:** Once it wins a bid, it calls the internal ML models to "simulate" the power consumption and reports the final result back to the Blockchain.

## 💰 Business Model & Monetization

To "gain money" as the platform owner (The Marketplace Operator), you act as the middleman between users who need compute and companies who provide it.

### How you make money:
1.  **Transaction Fees (Gas Fees):** Charge a small fee for every Job Request submitted or every Auction won.
2.  **Commission (The "Cut"):** Take a percentage (e.g., 2-5%) of the total cost paid by the user to the winning datacenter.
3.  **Subscription/Membership:** Companies pay a monthly fee to be "Certified Providers" on your blockchain.
4.  **Energy Credits:** You can issue "Green Tokens" for low-power bids and charge for trading them.

---

## 🏗️ Practical Node Requirements

### 1. What YOU (The Platform) Host:
You host the **Core Infrastructure**:
- **Orderer Nodes:** The "traffic police" of the blockchain that order transactions.
- **Certificate Authority (CA):** To give digital identities to new companies.
- **Global Orchestrator API:** The web interface where users submit jobs.

### 2. What THEY (The Companies) Host:
Each datacenter (CPU Co, GPU Co) needs to host a **Peer Node**:
- **The Ledger:** A copy of the blockchain so they can verify the auction.
- **The Local Orchestrator:** The Python agent that runs their ML models.
- **Chaincode (Smart Contract):** A copy of the rules they must follow.

> **Note:** If a company doesn't want to host a full node, you can host a "Managed Peer" for them and charge them an extra "Hosting Fee."

---

## 🛠️ Updated Roadmap

### Phase 1: Infrastructure Setup
- [ ] Setup the **Orderer** and **Organization 0 (Marketplace Admin)**.
- [ ] Create a channel (e.g., `compute-market-channel`).

### Phase 2: Onboarding
- [ ] Create scripts to generate "Join Requests" for new companies.
- [ ] Implement the **Billing Smart Contract** that automatically deducts your commission.

### Phase 2: Simulation Logic
- [ ] Create Python wrappers for the ML models in `prediction/` to serve as "Inference Engines" for the simulators.
- [ ] Implement the `CPU_DC_Agent` and `GPU_DC_Agent` that poll the blockchain.

### Phase 3: Integration & Testing
- [ ] End-to-end test: Client submits job -> GPU DC picks it up -> Power is predicted -> Report is logged on BC -> Client notified.

### Phase 4: Visualization
- [ ] Dashboard to monitor blockchain transactions and real-time power consumption of different "Companies".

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
