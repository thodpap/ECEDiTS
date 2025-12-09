# ECEDiTS — Setup & Run Guide (Fabric + fabric‑sdk‑py + API)

This document explains, in detail, how to set up and run the Fabric-based parts of this repository (thodpap/ECEDiTS) using the Python Fabric SDK (fabric-sdk-py) and the project's API. It covers installing prerequisites, installing Hyperledger Fabric (binaries + samples + Docker images), installing the fabric‑sdk‑py Python SDK, creating a Python virtual environment, installing the project's API dependencies and the exact run sequence to simulate the experiment:

1. transactions/fabric-py/fabric-sdk-py/reset_and_run.sh
2. python3 transactions/fabric-py/fabric-sdk-py/api/server.py  (gRPC server)
3. python3 transactions/fabric-py/fabric-sdk-py/api/server.py  (FastAPI backend) — NOTE: see corrections below
4. transactions/fabric-py/fabric-sdk-py/api/test_api.sh

Important note about step 2 and 3:
- The file transactions/fabric-py/fabric-sdk-py/api/server.py in this repository is a gRPC server (see detailed explanation below). It does not start a FastAPI/HTTP REST server. test_api.sh (step 4) expects a REST server at http://localhost:3000 — you must run the appropriate REST server process (see "Which server provides the HTTP endpoints?" below) if you want the curl-based integration script to work.

---

Table of contents
- Preconditions / system requirements
- Install system packages (Ubuntu / macOS notes)
- Install Docker & Docker Compose
- Install Hyperledger Fabric (binaries, docker images, fabric-samples)
- Install fabric-sdk-py (the Python Fabric SDK)
- Prepare the Python environment for the API
- Run sequence (the 4 commands) — exact commands + explanation of what each does and why (updated to reflect the actual repository files)
- Running servers in background / using tmux / systemd
- Troubleshooting & common errors
- Useful commands and logs to check

---

Preconditions / system requirements
- OS: Linux (Ubuntu 20.04/22.04 recommended) or macOS. Windows users should use WSL2 or a Linux VM.
- Docker: 20.10+ (required by Fabric)
- docker-compose (for the compose file used by reset_and_run.sh)
- Python 3.8+ (3.9/3.10 are commonly used)
- pip
- git
- curl or wget
- MongoDB (the gRPC server writes auction results to MongoDB at mongodb://localhost:27017/; see below)
- A working internet connection (to download docker images, Python packages, etc.)

Optional but recommended:
- tmux or screen for running multiple processes
- jq (for JSON parsing in scripts)

---

1) Install system packages (Ubuntu example)
These install compilation tools and development headers required by some Python packages (gRPC, cryptography).

Example (Ubuntu/Debian):
```bash
sudo apt update
sudo apt install -y git curl build-essential libssl-dev libffi-dev python3-venv python3-dev \
  apt-transport-https ca-certificates gnupg lsb-release
```

macOS:
- Use Homebrew to install dependencies: brew install openssl libffi python3

---

2) Install Docker & Docker Compose
Hyperledger Fabric uses Docker images for peers, orderers, and other components.

Docker (Ubuntu):
```bash
# install docker (official instructions)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
# add your user to docker group (may need logout/login)
sudo usermod -aG docker $USER
```

Docker Compose:
- The repository uses docker-compose (the script calls docker-compose -f ...). Install the docker-compose binary or use Docker Compose v2 plugin. Verify with:
```bash
docker-compose version  # or: docker compose version
```

Verify Docker:
```bash
docker version
docker info
```

---

3) Install Hyperledger Fabric binaries, docker images, and fabric-samples

The repository's Fabric orchestration is driven by docker-compose. You must have matching Fabric images available for the compose file referenced by reset_and_run.sh. For general Fabric setup follow the official Fabric docs; in short:

1. Clone fabric-samples and run the bootstrap script (choose versions compatible with the compose file in this repo). Example:
```bash
git clone https://github.com/hyperledger/fabric-samples.git
cd fabric-samples
# Follow the fabric-samples README / scripts/bootstrap.sh instructions and pick versions that match your network.
```

2. Ensure docker images required by your compose file are present (the compose file name is test/fixtures/docker-compose-2orgs-4peers-tls.yaml inside the repository path used by reset_and_run.sh).

---

4) Install fabric-sdk-py (Python Fabric SDK)
Recommended: install inside a Python virtual environment.

A typical install:
```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install git+https://github.com/hyperledger/fabric-sdk-py.git@master
```

If installation fails for grpcio/cryptography, ensure system build dependencies (libssl-dev, build-essential, python3-dev) are installed.

---

5) Prepare the Python environment for the API

Steps:
```bash
# from repository root
cd transactions/fabric-py/fabric-sdk-py
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
# Install API requirements
pip install -r requirements.txt
```

Ensure MongoDB is running (the server writes to mongodb://localhost:27017/ by default). There is a convenience script transactions/fabric-py/fabric-sdk-py/api/start_mongo.sh that may help start a local MongoDB instance (inspect it before running).

---

6) Run sequence — exact commands (repository-accurate) and what each actually does

Important: read and inspect the scripts before executing them. Below are exact behaviors based on the repository files.

Command 1: reset_and_run.sh
```bash
chmod +x transactions/fabric-py/fabric-sdk-py/reset_and_run.sh
./transactions/fabric-py/fabric-sdk-py/reset_and_run.sh
```

What this script does (explicit, exact steps from the file):
- Prints "🔴 Stopping and removing all Docker containers..." and forcibly removes all Docker containers: docker rm -f $(docker ps -aq). If there are none, it prints "No containers to remove."
- Prints "🗑️ Removing all Docker volumes..." and runs docker volume prune -f to remove unused Docker volumes. If you want to keep data, comment this line out.
- Exports an environment variable HLF_VERSION=1.4.6 (used by downstream scripts or compose files expecting a Fabric 1.4.x image tag).
- Starts the Fabric network via docker-compose using the compose file at test/fixtures/docker-compose-2orgs-4peers-tls.yaml with --build (docker-compose -f test/fixtures/docker-compose-2orgs-4peers-tls.yaml up --build).

Why this exact sequence:
- It ensures a clean Docker environment (no stale containers/volumes), sets the Fabric version used by any scripts or compose templates, and brings up the Fabric network defined in the repository's test fixtures compose file (two orgs, four peers, TLS enabled). The compose file is responsible for launching orderer(s), peer(s), and any supporting services referenced there. If you wish to keep data stored in MongoDB for testing purposes, don't run this script. Instead, run
```
docker-compose -f test/fixtures/docker-compose-2orgs-4peers-tls.yaml up --build
```

What to watch for after running:
- docker-compose will stream logs for the started containers. Ensure peers and orderer enter healthy/running states.
- If you prefer the network to run in background, append -d to the docker-compose command. The script uses `up --build` (no -d), so it will run in foreground unless modified.

Command 2: Start the gRPC server (server.py)
```bash
# run from repository root or from inside transactions/fabric-py/fabric-sdk-py
python3 transactions/fabric-py/fabric-sdk-py/api/server.py
```

What server.py actually is and what it does (line-for-line–based summary of behavior):
- server.py implements a gRPC server (it uses grpc and test_pb2_grpc).
- When an apiServicer instance is created, its constructor calls initiate_fabric() which:
  - Creates a fabric-sdk-py Client using the network profile at test/fixtures/network.json.
  - Gets the Admin user for org1: cli.get_user('org1.example.com', 'Admin').
  - Uses asyncio to create a channel named 'businesschannel' (channel_profile 'TwoOrgsChannel') by calling cli.channel_create with orderer='orderer.example.com' and config_yaml='test/fixtures/e2e_cli/'.
  - Joins peers peer0.org1.example.com and peer1.org1.example.com to the channel via cli.channel_join.
  - Calls cli.new_channel('businesschannel') locally in the SDK.
  - Sets GOPATH to test/fixtures/chaincode (so go chaincode packaging/installation finds chaincode sources there).
  - Installs chaincode `example_cc` version `v1.0` on peers peer0.org1.example.com and peer1.org1.example.com using cli.chaincode_install.
  - Instantiates chaincode `example_cc` v1.0 on the channel 'businesschannel' with initial args ['10.0.0.0', '9000', '10.0.0.1', '9000'] by calling cli.chaincode_instantiate. What this means practically is that "Node with ip 10.0.0.0 has an initial balance of 9000" and so forth.
  - After initial instantiation, the script prepares sample IP/balance pairs and then loops through them to repeatedly:
    - Install newer chaincode versions (v2.0, v2.1, ...) using cli.chaincode_install. Each upgrade adds more nodes to the network.
    - Upgrade the chaincode on the channel using cli.chaincode_upgrade with corresponding args for that upgrade batch.
- The initiate_fabric function returns cli, org1_admin, loop to the apiServicer instance for later use.
- The apiServicer sets up a local MongoDB client connected to mongodb://localhost:27017/, uses database `auctionDB` and collection `bids`.
- apiServicer exposes gRPC methods (as defined in test.proto):
  - StartAuction(request): starts server-side auction state, records the initiating workload_id, ip, cpu_name, time, starts a 30-second timer (start_auction_timer) and returns a Message acknowledging auction started.
  - receiveBid(request): accepts bids only while an auction is active and for the current workload_id; appends bids to internal list `self.bids` and returns a Message confirming acceptance.
  - GetClientCpu(request): returns CPU information stored from the StartAuction request.
  - GetWorkloadHistory(request): looks up a document in MongoDB `bids` collection by workload_id and returns a WorkloadHistory protobuf built from the document (or empty if no doc).
  - GetAuctionResult(request): after auction end, returns winner/final_price information, and custom messages depending on whether the requesting address won.
- start_auction_timer:
  - Starts a threading.Timer(30, end_auction) so auctions run for 30 seconds (test duration).
  - When timer fires, end_auction runs resources1.run_auction(self.bids) to compute the auction result.
  - Saves auction details and bids into MongoDB (collection `bids`) including timestamp and the computed auction_result.
  - Calls insert_to_ledger(self.loop, self.cli, self.org1_admin, winner, self.ip, final_price) to write a payment/settlement to the Fabric ledger by invoking chaincode via cli.chaincode_invoke with args [sender, receiver, amount].
- Finally, the serve() function:
  - Creates a gRPC server with ThreadPoolExecutor(max_workers=10).
  - Registers the apiServicer implementation with test_pb2_grpc.add_firstApiServicer_to_server.
  - Binds the server to the insecure port "[::]:50051" and starts it (server.start(); server.wait_for_termination()).

Why run this:
- This process runs the gRPC API that coordinates auctions, stores auction history in MongoDB, and uses fabric-sdk-py to create the Fabric channel/peers, install and instantiate the example chaincode, perform upgrades, and finally invoke chaincode to record settlement/payment when auctions complete.

What to check while it runs:
- Server logs will print progress messages: channel creation/joining, chaincode installation/instantiation/upgrade messages, auction start/end prints, and "✅ Invoke called for payment..." when chaincode invoke is executed.
- MongoDB must be reachable at mongodb://localhost:27017/ (default used by server.py) before starting server.py, otherwise the server will fail when it tries to connect to the DB.
- Fabric network must be up (from reset_and_run.sh) and network.json and the chaincode sources must exist at test/fixtures/.. paths used by the code.

Command 3: FastAPI backend
- Important correction: transactions/fabric-py/fabric-sdk-py/api/server.py in this repository does NOT start a FastAPI backend. The FastAPI backend is started like this :
```
python3 transactions/fabric-py/fabric-sdk-py/api/api.py
```

Command 4: test_api.sh
```bash
chmod +x transactions/fabric-py/fabric-sdk-py/api/test_api.sh
./transactions/fabric-py/fabric-sdk-py/api/test_api.sh
```

What test_api.sh does (explicitly, from the file):
- Sets BASE_URL="http://localhost:3000".
- Sends an HTTP GET request to the URL:
  http://localhost:3000/startAuction/workload123?cpu_name=ARM%20Phytium%20D3000%208%20Core%202500%20MHz&time=1000&ip=10.0.0.0
  (this is the "Start an auction" step).
- Sleeps 1 second.
- Then runs python api/trigger_bids.py which (in this repo) automates sending bid requests to the REST API (trigger_bids.py is present in the api/ folder and will issue multiple bid submissions). Basically in fabric-py/fabric-sdk-py/test/fixtures/worker we create the docker containers that simulate the nodes in the network which will run the workload. When trigger_bids is called from the test_api script, all of them (the nodes) submit bids based on their assigned CPU's and expected time to complete this workload. The assigned CPU's are on lines 14-18 of the fabric-py/fabric-sdk-py/test/fixtures/worker/worker.py file. Also, based on the time this workload is estimated to run on the bid's initiator CPU, the nodes calculate (based on the difference between their CPU's) their own time, and thus make bids. An LLM is used here to match the CPU's of the nodes to actual CPU's and find how they rank vs the initiator's CPU. After this, once a node has won the bidding, they execute the run_workload() function of the worker.py file, which basically downloads an image from dockerhub (right now a knapsack-solver which takes about 30 seconds to execute) and executes it. While it is executing, key performance metrics are printed to the screen. All of thr bids are saved to the MongoDB and the transaction is also logged in Fabric. Also check the view_balances.sh in api folder, which queries both the mongodb and the ledger to verify all of the data we need is being saved.

Why run this last:
- test_api.sh expects the REST HTTP endpoints to be available at port 3000; it exercises the end-to-end stack by initiating an auction and then invoking the trigger_bids.py client which submits bids and allows the auction to complete. The auction completion logic (in the gRPC server) runs for 30 seconds and will persist results to MongoDB and invoke chaincode to record the settlement.

---

Running multiple services (practical tips)
Because you must run multiple processes, here is the recommended approach:

1) Open 4 terminal tabs/windows and run each command about 20 seconds after the one before it:
- Terminal A: run reset_and_run.sh (or run it and then detach; the compose file may be run in the foreground).
- Terminal B: start the gRPC server (python3 .../server.py).
- Terminal C: start the FastAPI backend (python3 .../api.py)
- Terminal D: run test_api.sh

