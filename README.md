# ECEDiTS — Setup & Run Guide (Fabric + fabric‑sdk‑py + API)
Before all it would be wise to check:
- gpu_guides.md


Setup and run the Fabric-based parts of this repository using fabric-sdk-py and the project's API.

**Run sequence:**
Above all run in the terminal inside the repository's folder this:
'cd transactions/fabric-py/fabric-sdk-py && source venv/bin/activate'
1. reset_and_run.sh
2. python3 api/server.py  (gRPC server)
3. python3 api/api.py  (FastAPI backend)
4. api/test_api.sh

**Note:** server.py is a gRPC server, not FastAPI. Use api.py for the REST server at http://localhost:3000.

---

**Contents:**
- Install system packages
- Install Docker & Docker Compose
- Install Fabric binaries (configtxgen, cryptogen)
- Prepare Python environment
- Run sequence (4 commands with explanations)

---
1) Install system packages

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install -y git curl build-essential libssl-dev libffi-dev python3-venv python3-dev \
  apt-transport-https ca-certificates gnupg lsb-release
```

**macOS:** `brew install openssl libffi python3`

---

2) Install Docker & Docker Compose

**Ubuntu:**
```bash
# install docker (official instructions)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
# add your user to docker group (may need logout/login)
sudo usermod -aG docker $USER
```

**Verify:**
```bash
docker compose version
docker version
```

---

3) Prepare Python environment

```bash
cd transactions/fabric-py/fabric-sdk-py
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .
mkdir fabric-bin
curl -L https://github.com/hyperledger/fabric/releases/download/v1.4.6/hyperledger-fabric-linux-amd64-1.4.6.tar.gz | tar -C fabric-bin -vxz
```

Ensure MongoDB is running at `mongodb://localhost:27017/` (use `api/start_mongo.sh` if available).

---


4) Run Sequence

**Command 1: reset_and_run.sh**
```bash
chmod +x reset_and_run.sh
./reset_and_run.sh
```

This script:
- Removes all Docker containers and volumes (HLF_VERSION=1.4.6)
- Starts the Fabric network (2 orgs, 4 peers, TLS enabled)

To keep data, use instead:
```bash
docker compose -f test/fixtures/docker-compose-2orgs-4peers-tls.yaml up --build
```

**Command 2: Start gRPC server**
```bash
python3 api/server.py
```

This server:
- Creates Fabric channel 'businesschannel' with 2 peers (org1)
- Installs and instantiates chaincode `example_cc` v1.0
- Handles auction management (30-second auctions)
- Stores bids in MongoDB (`auctionDB.bids`)
- Exposes gRPC methods: `StartAuction`, `receiveBid`, `GetClientCpu`, `GetWorkloadHistory`, `GetAuctionResult`
- Writes settlement transactions to Fabric ledger
- Binds to port `[::]:50051` (gRPC)

**Command 3: Start FastAPI backend**
```bash
python3 api/api.py
```

Provides REST API at `http://localhost:3000` for external clients.

**Command 4: Run integration test**
```bash
chmod +x api/test_api.sh
./api/test_api.sh
```

This script:
- Starts an auction at `http://localhost:3000/startAuction/...`
- Runs `api/trigger_bids.py` to simulate bid submissions from worker nodes
- Worker nodes (docker containers) evaluate bids based on CPU ranking
- Winner downloads and executes a workload (knapsack-solver, ~30s)
- All bids saved to MongoDB and ledger
- Check `api/view_balances.sh` to verify data in MongoDB and Fabric

---

**Running all services**

Open 4 terminal tabs and run ~20 seconds apart:
1. Terminal A: `./reset_and_run.sh`
2. Terminal B: `python3 api/server.py`
3. Terminal C: `python3 api/api.py`
4. Terminal D: `./api/test_api.sh`

