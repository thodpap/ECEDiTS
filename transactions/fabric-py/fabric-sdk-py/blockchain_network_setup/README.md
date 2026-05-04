# Blockchain Network: The Immutable Settlement Layer

This directory manages the Hyperledger Fabric infrastructure that provides the trust and settlement foundation for the ECEDiTS marketplace.

## Analytical Overview

### The Trust Model
In a decentralized resource marketplace, trust is established through an immutable ledger. The blockchain layer ensures that:
- **Settlement Finality:** Once an auction is won and recorded on the ledger, the payment is guaranteed and non-repudiable.
- **Auditability:** Every transaction—from initial balance setup to final workload payment—is cryptographically signed and stored across Org1 and Org2.

### Architectural Efficiency: The Wrapper Pattern
Rather than maintaining a heavy, fork-of-a-fork of the Hyperledger Fabric binaries, this setup employs a "Proxy/Wrapper" design. 
- **Symbiotic Link:** `network.sh` acts as a proxy to the existing `fabric-samples/test-network`. 
- **Advantage:** This minimizes the project's disk footprint and ensures compatibility with upstream Fabric updates while maintaining the specific configurations (channel name, CAs) required for the ECEDiTS SDK.

## Technical Configuration

### The `businesschannel`
The core of the network is the `businesschannel`. It is designed for multi-org participation (Org1 and Org2), simulating a realistic scenario where different datacenter providers or clients participate in a shared economy.

### Identity & Access (CAs)
The network is brought up with `-ca` flags, enabling the use of Certificate Authorities. This is critical for the `fabric-sdk-py` Global Orchestrator to:
- Dynamically enroll users.
- Authenticate Org-specific admins who have the authority to install and upgrade chaincode.

## Operational Procedures

### Initialization
```bash
./network.sh up createChannel -c businesschannel -ca
```
This command performs several analytical steps:
1. **Container Orchestration:** Launches Orderers and Peers.
2. **Consensus Establishment:** Orchestrates the Genesis block for the `businesschannel`.
3. **Identity Bootstrapping:** Generates MSP (Membership Service Provider) credentials for both organizations.

### Lifecycle Management
The network is designed for transient development and robust simulation. Use `./network.sh down` to purge all state, ensuring that each simulation run begins from a clean, verifiable state.

## Strategic Integration
The Blockchain Network is strictly an "infrastructure-only" layer. It provides the *capacity* for transactions; the *logic* for those transactions resides in the `chaincode/` directory (managed by the Global Orchestrator) and is orchestrated via the Python SDK.
