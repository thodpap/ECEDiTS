from concurrent import futures
import grpc
import logging
import os
import test_pb2
import test_pb2_grpc
import resources1
import threading
from pymongo import MongoClient
from datetime import datetime
import asyncio
from hfc.fabric import Client


AUCTION_DURATION_SECONDS = int(os.getenv("AUCTION_DURATION_SECONDS", "420"))
CPU_EXPECTED_BIDS = int(os.getenv("CPU_EXPECTED_BIDS", "3"))
GPU_EXPECTED_BIDS = int(os.getenv("GPU_EXPECTED_BIDS", "2"))


def _parse_node_set(env_name: str, default_csv: str) -> set[str]:
    raw = os.getenv(env_name, default_csv)
    return {item.strip() for item in raw.split(",") if item.strip()}


CPU_FREE_NODES = _parse_node_set("CPU_FREE_NODES", "10.0.0.1,10.0.0.2,10.0.0.3")
GPU_FREE_NODES = _parse_node_set("GPU_FREE_NODES", "10.0.0.4,10.0.0.5")


def decode_resource_tagged_model(raw_model: str):
    """Decode model tags in the form GPU::<model> or CPU::<model>."""
    model = raw_model or ""
    if model.startswith("GPU::"):
        return "gpu", model.replace("GPU::", "", 1)
    if model.startswith("CPU::"):
        return "cpu", model.replace("CPU::", "", 1)
    return "cpu", model

def initiate_fabric():
    loop = asyncio.get_event_loop()
    cli = Client(net_profile="test/fixtures/network.json")
    org1_admin = cli.get_user('org1.example.com', 'Admin')

    response = loop.run_until_complete(cli.channel_create(
        orderer='orderer.example.com',
        channel_name='businesschannel',
        requestor=org1_admin,
        config_yaml='test/fixtures/e2e_cli/',
        channel_profile='TwoOrgsChannel'
    ))
    if not (response == True):
        print('Error creating channel')
        return
    
    responses = loop.run_until_complete(cli.channel_join(
               requestor=org1_admin,
               channel_name='businesschannel',
               peers=['peer0.org1.example.com',
                      'peer1.org1.example.com'],
               orderer='orderer.example.com'
               ))
    if not (len(responses) == 2):
        print('Error joining channel')
        return

    cli.new_channel('businesschannel')
    import os
    gopath_bak = os.environ.get('GOPATH', '')
    gopath = os.path.normpath(os.path.join(
                        os.path.dirname(os.path.realpath('__file__')),
                        'test/fixtures/chaincode'
                        ))
    os.environ['GOPATH'] = os.path.abspath(gopath)

    responses = loop.run_until_complete(cli.chaincode_install(
               requestor=org1_admin,
               peers=['peer0.org1.example.com',
                      'peer1.org1.example.com'],
               cc_path='github.com/example_cc',
               cc_name='example_cc',
               cc_version='v1.0'
               ))
    if isinstance(responses, list) and responses[0].response.status == 200:
        print("✅ Chaincode installed successfully.")
    else:
        print("❌ Chaincode installation failed.")
        print(f"Response: {responses[0]}")
        return
    
    # TODO : remove this in future, is for sample balances
    args = ['10.0.0.0', '9000', 
            '10.0.0.1', '9000']
        
    response = loop.run_until_complete(cli.chaincode_instantiate(
        requestor=org1_admin,
        channel_name='businesschannel',
        peers=['peer0.org1.example.com'],
        args=args,
        cc_name='example_cc',
        cc_version='v1.0',
        collections_config=None,  # optional
        transient_map=None,       # optional
        wait_for_event=True       # optional
    ))

    if isinstance(response, dict) and response.get('name') == 'example_cc':
        print("✅ Chaincode instantiated successfully.")
        print(f"Initial setup is : {args}")
    else:
        print("❌ Chaincode instantiation failed.")
        print(f"Response: {response}")

    
    # Prepare IP/balance pairs
    all_args = []
    for i in range(2, 12):
        all_args.append(f"10.0.0.{i}")
        all_args.append("9000")  # balance

    # Loop in chunks of 4 args (2 IPs per upgrade)
    base_version = 2
    for i in range(0, len(all_args), 4):
        args = all_args[i:i+4]
        version = f"v{base_version}.{i//4}"  # e.g., v2.0, v2.1, v2.2...

        # Step 1: Install new version
        responses = loop.run_until_complete(cli.chaincode_install(
            requestor=org1_admin,
            peers=['peer0.org1.example.com', 'peer1.org1.example.com'],
            cc_path='github.com/example_cc',
            cc_name='example_cc',
            cc_version=version
        ))

        if isinstance(responses, list) and hasattr(responses[0], 'response') and responses[0].response.status == 200:
            print(f"✅ Chaincode {version} installed successfully for args: {args}")
        else:
            print(f"❌ Chaincode installation failed for version {version}")
            print(f"Response: {responses}")
            continue  # skip upgrade if install failed

        # Step 2: Upgrade the chaincode on the channel
        response = loop.run_until_complete(cli.chaincode_upgrade(
            requestor=org1_admin,
            channel_name='businesschannel',
            peers=['peer0.org1.example.com'],
            args=args,
            cc_name='example_cc',
            cc_version=version,
            collections_config=None,
            transient_map=None,
            wait_for_event=True
        ))

        if isinstance(response, dict) and response.get('version') == version:
            print(f"✅ Chaincode {version} upgraded successfully for args: {args}")
        else:
            print(f"❌ Chaincode upgrade failed for version {version} and args: {args}")
            print(f"Response: {response}")
    
    return cli, org1_admin, loop

def insert_to_ledger(loop, cli, admin, sender, receiver, amount):
    rounded_amount = round(amount)
    args = [f'{sender}', f'{receiver}', f'{rounded_amount}']
    response = loop.run_until_complete(cli.chaincode_invoke(
                    requestor=admin,
                    channel_name='businesschannel',
                    peers=['peer0.org1.example.com'],
                    args=args,
                    cc_name='example_cc',
                    transient_map=None, # optional, for private data
                    wait_for_event=True, # for being sure chaincode invocation has been commited in the ledger, default is on tx event
                    #cc_pattern='^invoked*' # if you want to wait for chaincode event and you have a `stub.SetEvent("invoked", value)` in your chaincode
                    ))
    print(f"✅ Invoke called for payment of {args[2]} made from {args[0]} to {args[1]}")


class apiServicer(test_pb2_grpc.firstApiServicer):

    def __init__(self):
        # self.db = resources1.read_route_guide_database()
        self.cli, self.org1_admin, self.loop = initiate_fabric()
        self.bids = []
        self.auction_active = False
        self.auction_result = None
        self.lock = threading.Lock()
        self.ip = '10.0.0.0'
        self.client_cpu = None
        self.client_time = None
        self.client_ip = None
        self.client_workload_type = "cpu"

        # MongoDB setup
        client = MongoClient("mongodb://localhost:27017/")
        self.mongo_db = client["auctionDB"]
        self.bids_collection = self.mongo_db["bids"]

        # Track workload IDs
        self.current_workload_id = None
        self.auction_timer = None

    def _get_required_nodes_locked(self) -> set[str]:
        if self.client_workload_type == "gpu":
            return set(GPU_FREE_NODES)
        return set(CPU_FREE_NODES)

    def _get_unique_bid_addresses_locked(self) -> set[str]:
        return {bid.server.address for bid in self.bids}

    def _all_required_bids_received_locked(self) -> bool:
        required_nodes = self._get_required_nodes_locked()
        bidder_nodes = self._get_unique_bid_addresses_locked()

        # Preferred mode: exact node coverage from configured free-node sets.
        if required_nodes:
            missing_nodes = required_nodes - bidder_nodes
            if missing_nodes:
                print(
                    f"Waiting for remaining {self.client_workload_type.upper()} bids from: "
                    f"{sorted(missing_nodes)}",
                    flush=True,
                )
                return False
            return True

        # Fallback mode: count-based if no free-node set configured.
        expected_bids = GPU_EXPECTED_BIDS if self.client_workload_type == "gpu" else CPU_EXPECTED_BIDS
        return expected_bids > 0 and len(bidder_nodes) >= expected_bids

    def _finalize_auction_locked(self, ended_early: bool = False) -> None:
        if not self.auction_active:
            return

        if self.auction_timer is not None:
            self.auction_timer.cancel()
            self.auction_timer = None

        self.auction_active = False
        self.auction_result = resources1.run_auction(self.bids)

        # Save auction to MongoDB
        self.bids_collection.insert_one({
            "workload_id": self.current_workload_id,
            "created_at": datetime.utcnow(),
            "initiator_cpu": self.client_cpu,
            "initiator_resource": self.client_workload_type,
            "server_ip": self.ip,
            "initiator_location": self.client_time,
            "bids": [
                {
                    "price": bid.price,
                    "expected_kW": bid.expected_kW,
                    "expected_time": bid.expected_time,
                    "address": bid.server.address,
                    "timestamp": datetime.utcnow(),
                    "cpu_model": decode_resource_tagged_model(bid.cpu_model)[1],
                    "resource_type": decode_resource_tagged_model(bid.cpu_model)[0],
                    "location": bid.location,
                }
                for bid in self.bids
            ],
            "auction_result": {
                "winner": self.auction_result.winner,
                "bid_price": self.auction_result.bid_price,
                "final_price": self.auction_result.final_price,
            },
        })

        # Insert winner payment to ledger only when a winner exists.
        if self.auction_result.winner:
            insert_to_ledger(
                self.loop,
                self.cli,
                self.org1_admin,
                self.auction_result.winner,
                self.ip,
                self.auction_result.final_price,
            )
        else:
            print(f"No winner for {self.current_workload_id}; skipping ledger invoke")

        if ended_early:
            print(
                f"Auction ended for {self.current_workload_id} as all free nodes submitted bids.",
                flush=True,
            )
        print(f"Auction ended for {self.current_workload_id} :", self.auction_result)


    def StartAuction(self, request, context):
        with self.lock:
            if self.auction_active:
                return test_pb2.Message(contents=f"❌ Auction already running for {self.current_workload_id}")

            if self.auction_timer is not None:
                self.auction_timer.cancel()
                self.auction_timer = None

            self.current_workload_id = request.workload_id
            self.client_ip = request.ip
            self.client_workload_type, self.client_cpu = decode_resource_tagged_model(request.cpu_name)
            self.client_time = request.time
            self.bids = []
            self.auction_active = True
            self.auction_result = None

            print(f"✅ Auction started for workload {self.current_workload_id} from {self.client_ip}")
            print(
                f"Execution time for client was {self.client_time} on {self.client_workload_type}: {self.client_cpu}"
            )
            expected_nodes = sorted(self._get_required_nodes_locked())
            if expected_nodes:
                print(
                    f"Expected bidder nodes for {self.current_workload_id}: {expected_nodes}",
                    flush=True,
                )
            self.start_auction_timer()

            return test_pb2.Message(
                contents=(
                    f"Auction started for {self.current_workload_id} with ip: {self.client_ip}. "
                    f"Client workload execution estimation is {self.client_time} "
                    f"on {self.client_workload_type}: {self.client_cpu}"
                )
            )


    def GetWorkloadHistory(self, request, context):
        # Return the most recent auction record for this workload_id.
        doc = self.bids_collection.find_one(
            {"workload_id": request.workload_id},
            sort=[("_id", -1)],
        )
        if not doc:
            return test_pb2.WorkloadHistory(workload_id=request.workload_id)
        
        # Convert DB document into protobuf
        return test_pb2.WorkloadHistory(
            workload_id=doc.get("workload_id", request.workload_id),
            initiator_cpu=doc.get("initiator_cpu", ""),
            server_ip=doc.get("server_ip", ""),
            initiator_location=doc.get("initiator_location", ""),
            bids=[
                test_pb2.BidEntry(
                    price=bid["price"],
                    expected_kW=bid["expected_kW"],
                    expected_time=bid["expected_time"],
                    address=bid["address"],
                    timestamp=bid["timestamp"].isoformat() if bid.get("timestamp") else "",
                    cpu=bid["cpu_model"],
                    location=bid["location"]
                )
                for bid in doc.get("bids", [])
            ],
            winner=doc["auction_result"]["winner"],
            bid_price=doc["auction_result"]["bid_price"],
            final_price=doc["auction_result"]["final_price"],
        )

    def start_auction_timer(self):
        def schedule_check():
            self.auction_timer = threading.Timer(AUCTION_DURATION_SECONDS, end_auction_check)
            self.auction_timer.daemon = True
            self.auction_timer.start()

        def end_auction_check():
            with self.lock:
                if not self.auction_active:
                    return

                # Keep waiting until at least one bid exists.
                if len(self.bids) == 0:
                    print(
                        f"No bids yet for {self.current_workload_id}; waiting another {AUCTION_DURATION_SECONDS}s",
                        flush=True,
                    )
                    schedule_check()
                    return

                # Keep waiting until all free nodes submit bids.
                if not self._all_required_bids_received_locked():
                    print(
                        f"Bids received but not complete for {self.current_workload_id}; "
                        f"waiting another {AUCTION_DURATION_SECONDS}s",
                        flush=True,
                    )
                    schedule_check()
                    return

                self._finalize_auction_locked(ended_early=False)

        print(
            f"Starting auction timer for {self.current_workload_id}: "
            f"{AUCTION_DURATION_SECONDS}s",
            flush=True,
        )
        schedule_check()

    def GetClientCpu(self, request, context):
        tagged_model = f"{self.client_workload_type.upper()}::{self.client_cpu}"
        return test_pb2.CpuInfo(cpu=tagged_model, time=self.client_time)

    def receiveBid(self, request, context):
        with self.lock:
            if not self.auction_active:
                return test_pb2.Message(contents="❌ No active auction. Please wait for StartAuction.")

            if request.workload_id != self.current_workload_id:
                return test_pb2.Message(contents=f"❌ Invalid workload ID. Expected {self.current_workload_id}, got {request.workload_id}")

            bid_resource_type, _ = decode_resource_tagged_model(request.cpu_model)
            if bid_resource_type != self.client_workload_type:
                return test_pb2.Message(
                    contents=(
                        f"❌ Bid rejected. Workload {self.current_workload_id} requires "
                        f"{self.client_workload_type.upper()} bids."
                    )
                )

            self.bids.append(request)
            print(f"📥 Bid received for {self.current_workload_id}: {request}")

            if self._all_required_bids_received_locked():
                self._finalize_auction_locked(ended_early=True)

            return test_pb2.Message(contents="✅ Bid accepted")



    def GetAuctionResult(self, request, context):
        with self.lock:
            if self.auction_result is None:
                return test_pb2.AuctionResult(
                    winner="", bid_price=0, final_price=0, msg="Auction still running"
                )
            
            if request.address == self.auction_result.winner:
                return test_pb2.AuctionResult(
                    winner=self.auction_result.winner,
                    bid_price=self.auction_result.bid_price,
                    final_price=self.auction_result.final_price,
                    msg=f"🎉 You won the auction for {self.current_workload_id}! "
                        f"Your bid was {self.auction_result.bid_price}, "
                        f"but you pay {self.auction_result.final_price}"
                )
            else:
                return test_pb2.AuctionResult(
                    winner=self.auction_result.winner,
                    bid_price=self.auction_result.bid_price,
                    final_price=self.auction_result.final_price,
                    msg=f"You lost {self.current_workload_id}. Winner is {self.auction_result.winner} "
                        f"with bid {self.auction_result.bid_price}, pays {self.auction_result.final_price}"
                )
    

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    test_pb2_grpc.add_firstApiServicer_to_server(
        apiServicer(), server
    )
    server.add_insecure_port("[::]:50051")
    server.start()
    server.wait_for_termination()

if __name__ == "__main__":
    logging.basicConfig()
    serve()