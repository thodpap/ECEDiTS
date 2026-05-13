from concurrent import futures
import grpc
import logging
import os
import test_pb2
import test_pb2_grpc
import resources1
import threading
import csv_db as db
import requests
import time
from datetime import datetime
import asyncio
from hfc.fabric import Client


AUCTION_DURATION_SECONDS = int(os.getenv("AUCTION_DURATION_SECONDS", "45"))

# No longer using DB_CONFIG for CSV database
DB_DIR = os.getenv("DB_DIR", "./db_data")


def decode_resource_tagged_model(raw_model: str):
    """Decode model tags in the form GPU::<model> or CPU::<model>."""
    model = raw_model or ""
    if model.startswith("GPU::"):
        return "gpu", model.replace("GPU::", "", 1)
    if model.startswith("CPU::"):
        return "cpu", model.replace("CPU::", "", 1)
    return "cpu", model

def initiate_fabric(loop):
    cli = Client(net_profile="test/fixtures/network.json")
    org1_admin = cli.get_user('org1.example.com', 'Admin')

    try:
        loop.run_until_complete(cli.channel_create(
            orderer='orderer.example.com',
            channel_name='businesschannel',
            requestor=org1_admin,
            config_yaml='test/fixtures/e2e_cli/',
            channel_profile='TwoOrgsChannel'
        ))
        print("✅ Channel 'businesschannel' created or already exists.")
    except Exception as e:
        print(f"ℹ️ Channel creation info: {e}")
    
    try:
        loop.run_until_complete(cli.channel_join(
                   requestor=org1_admin,
                   channel_name='businesschannel',
                   peers=['peer0.org1.example.com',
                          'peer1.org1.example.com'],
                   orderer='orderer.example.com'
                   ))
        print("✅ Peers joined 'businesschannel'.")
    except Exception as e:
        print(f"ℹ️ Peer join info: {e}")

    cli.new_channel('businesschannel')
    import os
    gopath_bak = os.environ.get('GOPATH', '')
    gopath = os.path.normpath(os.path.join(
                        os.path.dirname(os.path.realpath('__file__')),
                        'chaincode'
                        ))
    os.environ['GOPATH'] = os.path.abspath(gopath)

    try:
        responses = loop.run_until_complete(cli.chaincode_install(
                   requestor=org1_admin,
                   peers=['peer0.org1.example.com',
                          'peer1.org1.example.com'],
                   cc_path='github.com/example_cc',
                   cc_name='example_cc',
                   cc_version='v1.0'
                   ))
        print("✅ Chaincode 'example_cc' installed.")
    except Exception as e:
        print(f"ℹ️ Chaincode install info: {e}")
    
    # Prepare all initial participant balances (10.0.0.0 to 10.0.0.13)
    init_args = []
    for i in range(0, 14):
        init_args.append(f"10.0.0.{i}")
        init_args.append("10000")
        
    try:
        response = loop.run_until_complete(cli.chaincode_instantiate(
            requestor=org1_admin,
            channel_name='businesschannel',
            peers=['peer0.org1.example.com'],
            args=init_args,
            cc_name='example_cc',
            cc_version='v1.0',
            collections_config=None,
            transient_map=None,
            wait_for_event=True
        ))
        print("✅ Chaincode 'example_cc' instantiated with all participant balances.")
    except Exception as e:
        print(f"ℹ️ Chaincode instantiate info: {e}")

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
                    ))
    print(f"✅ Invoke called for payment of {args[2]} made from {args[0]} to {args[1]}")

def insert_bid_to_ledger(loop, cli, admin, workload_id, bidder_ip, price):
    args = [f'{workload_id}', f'{bidder_ip}', f'{price}']
    try:
        response = loop.run_until_complete(cli.chaincode_invoke(
                        requestor=admin,
                        channel_name='businesschannel',
                        peers=['peer0.org1.example.com'],
                        args=args,
                        cc_name='example_cc',
                        fcn='recordBid',
                        wait_for_event=True,
                        ))
        print(f"✅ Bid from {bidder_ip} for {workload_id} recorded on ledger")
    except Exception as e:
        print(f"❌ Failed to record bid on ledger: {e}")

def finalize_auction_on_ledger(loop, cli, admin, workload_id, initiator_id):
    args = [f'{workload_id}', f'{initiator_id}']
    try:
        response = loop.run_until_complete(cli.chaincode_invoke(
                        requestor=admin,
                        channel_name='businesschannel',
                        peers=['peer0.org1.example.com'],
                        args=args,
                        cc_name='example_cc',
                        fcn='finalizeAuction',
                        wait_for_event=True,
                        ))
        print(f"✅ Auction {workload_id} finalized on ledger: {response}")
        return response
    except Exception as e:
        print(f"❌ Failed to finalize auction on ledger: {e}")
        return None

def publish_workload_to_ledger(loop, cli, admin, workload_id, workload_type, cpu_name, time_req):
    args = [f'{workload_id}', f'{workload_type}', f'{cpu_name}', f'{time_req}']
    try:
        response = loop.run_until_complete(cli.chaincode_invoke(
                        requestor=admin,
                        channel_name='businesschannel',
                        peers=['peer0.org1.example.com'],
                        args=args,
                        cc_name='example_cc',
                        fcn='publishWorkload',
                        wait_for_event=True,
                        ))
        print(f"🔗 Workload {workload_id} published to blockchain ledger", flush=True)
    except Exception as e:
        print(f"❌ Failed to publish workload to ledger: {e}", flush=True)


class apiServicer(test_pb2_grpc.firstApiServicer):

    def __init__(self):
        print("[Global Orchestrator] Initializing apiServicer...", flush=True)
        self.cli = None
        self.org1_admin = None
        self.loop = None
        self.fabric_ready = False

        # Start Fabric init in background
        threading.Thread(target=self._init_fabric_async, daemon=True).start()

        self.bids = []
        self.auction_active = False
        self.auction_result = None
        self.lock = threading.Lock()
        self.ip = '10.0.0.0'
        self.client_cpu = None
        self.client_time = None
        self.client_ip = None
        self.client_workload_type = "cpu"

        # CsvDb setup is handled globally in csv_db.py

        # Track workload IDs
        self.current_workload_id = None
        self.auction_timer = None
        self.auction_start_time = None

        # Dynamic Cluster Discovery
        self.active_clusters = {} # {cluster_id: ClusterInfo + status}
        self.cluster_lock = threading.Lock()

        # Load manual clusters from ENV if provided
        self._load_manual_clusters()
        
        # Load existing clusters from DB (supplemental)
        self._load_clusters_from_db()

        # Start telemetry collection thread
        self.telemetry_thread = threading.Thread(target=self.telemetry_collection_task, daemon=True)
        self.telemetry_thread.start()

    def _load_manual_clusters(self):
        manual_ips = os.getenv("CLUSTER_IPS")
        if manual_ips:
            print(f"[Global Orchestrator] Loading manual clusters from ENV: {manual_ips}", flush=True)
            ips = [ip.strip() for ip in manual_ips.split(",") if ip.strip()]
            with self.cluster_lock:
                for i, ip in enumerate(ips):
                    cluster_id = f"manual_cluster_{i}"
                    # We assume these are CPU for now or we could use a format like IP:TYPE
                    c_type = "cpu"
                    if ":" in ip:
                        ip, c_type = ip.split(":")
                    
                    cluster = test_pb2.ClusterInfo(
                        cluster_id=cluster_id,
                        cluster_type=c_type,
                        orchestrator_ip=ip,
                        port=8000,
                        status="UP"
                    )
                    self.active_clusters[cluster_id] = cluster
                    print(f"✅ Manually added cluster {cluster_id} at {ip} ({c_type})")

    def _init_fabric_async(self):
        print("[Global Orchestrator] Starting background Blockchain Fabric initialization...", flush=True)
        try:
            # Create a new event loop for this thread
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)
            
            self.cli, self.org1_admin, _ = initiate_fabric(self.loop)
            self.fabric_ready = True
            print("✅ Blockchain Fabric initialized and ready", flush=True)
        except Exception as e:
            print(f"⚠️ Blockchain Fabric initialization failed: {e}. System will run without ledger features.", flush=True)

    def _load_clusters_from_db(self):
        print("[Global Orchestrator] Loading clusters from database...", flush=True)
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM registered_clusters")
            rows = cursor.fetchall()
            with self.cluster_lock:
                for row in rows:
                    cluster = test_pb2.ClusterInfo(
                        cluster_id=row['cluster_id'],
                        cluster_type=row['cluster_type'],
                        orchestrator_ip=row['orchestrator_ip'],
                        port=row['port'],
                        status="UNKNOWN" # Initial status until heartbeat/telemetry
                    )
                    self.active_clusters[row['cluster_id']] = cluster
                    print(f"Loaded cluster {row['cluster_id']} from DB (Status: UNKNOWN)")
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"❌ Error loading clusters from DB: {e}")

    def telemetry_collection_task(self):
        print("[Global Orchestrator] Starting background telemetry collection...", flush=True)
        while True:
            # Use dynamically discovered clusters for telemetry
            clusters_to_poll = []
            with self.cluster_lock:
                clusters_to_poll = list(self.active_clusters.values())

            for cluster in clusters_to_poll:
                orchestrator_host = f"{cluster.orchestrator_ip}:{cluster.port}"
                try:
                    url = f"http://{orchestrator_host}/telemetry"
                    response = requests.get(url, timeout=10)
                    resp = response.json()
                    
                    if response.status_code == 200:
                        # Mark as UP because the orchestrator responded
                        with self.cluster_lock:
                            if cluster.cluster_id in self.active_clusters:
                                self.active_clusters[cluster.cluster_id].status = "UP"

                        if resp: # If there's actually data
                            conn = self._get_db_connection()
                            cursor = conn.cursor()
                            for row in resp:
                                cursor.execute("""
                                    INSERT IGNORE INTO global_telemetry (cluster_ip, cluster_type, workload_id, watts, temp, cores_used, cpu_util, mem_util, timestamp)
                                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                                """, (
                                    cluster.orchestrator_ip,
                                    cluster.cluster_type,
                                    row['workload_id'],
                                    row['watts'],
                                    row['temp'],
                                    row['cores_used'],
                                    row['cpu_util'],
                                    row['mem_util'],
                                    row['timestamp']
                                ))
                            conn.commit()
                            cursor.close()
                            conn.close()
                            print(f"✅ Fetched {len(resp)} telemetry rows from {cluster.cluster_id} ({orchestrator_host})")
                except Exception as e:
                    print(f"⚠️ Telemetry fetch failed for {cluster.cluster_id} ({orchestrator_host}): {e}")
                    # Mark as DOWN
                    with self.cluster_lock:
                        if cluster.cluster_id in self.active_clusters:
                            self.active_clusters[cluster.cluster_id].status = "DOWN"
            
            time.sleep(60)

    def RegisterCluster(self, request, context):
        with self.cluster_lock:
            # Deduplicate: Remove any existing cluster with the same IP and Port
            # but a different cluster_id to prevent stale trigger attempts
            stale_ids = [
                cid for cid, c in self.active_clusters.items()
                if c.orchestrator_ip == request.orchestrator_ip and c.port == request.port and cid != request.cluster_id
            ]
            for cid in stale_ids:
                print(f"🗑️ Removing stale registration for {cid} at {request.orchestrator_ip}")
                del self.active_clusters[cid]

            request.status = "UP" # Initialize status
            self.active_clusters[request.cluster_id] = request
            print(f"📡 Cluster Registered: {request.cluster_id} ({request.cluster_type.upper()}) at {request.orchestrator_ip}:{request.port}")
            
            # Persist to CSV database
            try:
                conn = self._get_db_connection()
                cursor = conn.cursor()
                # If we have stale IDs, we should also clean them from DB
                if stale_ids:
                    format_strings = ','.join(['%s'] * len(stale_ids))
                    cursor.execute(f"DELETE FROM registered_clusters WHERE cluster_id IN ({format_strings})", tuple(stale_ids))
                
                cursor.execute("""
                    REPLACE INTO registered_clusters (cluster_id, cluster_type, orchestrator_ip, port)
                    VALUES (%s, %s, %s, %s)
                """, (request.cluster_id, request.cluster_type, request.orchestrator_ip, request.port))
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as e:
                print(f"❌ Error persisting cluster to CSV database: {e}")

        return test_pb2.Message(contents="✅ Cluster registration successful")

    def ListClusters(self, request, context):
        with self.cluster_lock:
            clusters = list(self.active_clusters.values())
            return test_pb2.ClusterList(clusters=clusters)

    def _get_db_connection(self):
        return db.connect()

    def _get_required_nodes_locked(self) -> set[str]:
        # Get active clusters of the required type from our dynamic registration map
        with self.cluster_lock:
            return {
                cluster.orchestrator_ip 
                for cluster in self.active_clusters.values() 
                if cluster.cluster_type.lower() == self.client_workload_type.lower()
            }

    def _get_unique_bid_addresses_locked(self) -> set[str]:
        return {bid.server.address for bid in self.bids}

    def _all_required_bids_received_locked(self) -> bool:
        required_nodes = self._get_required_nodes_locked()
        bidder_nodes = self._get_unique_bid_addresses_locked()

        if required_nodes:
            missing_nodes = required_nodes - bidder_nodes
            if missing_nodes:
                print(
                    f"Waiting for remaining {self.client_workload_type.upper()} bids from clusters: "
                    f"{sorted(missing_nodes)}",
                    flush=True,
                )
                return False
            return True
        
        # Fallback if no clusters registered yet
        return False

    def _finalize_auction_locked(self, ended_early: bool = False) -> None:
        if not self.auction_active:
            return

        if self.auction_timer is not None:
            self.auction_timer.cancel()
            self.auction_timer = None

        self.auction_active = False
        self.auction_result = resources1.run_auction(self.bids)

        # Save auction and bids to CSV database
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Find the winning bid's location
            winner_location = ""
            for bid in self.bids:
                if bid.server.address == self.auction_result.winner:
                    winner_location = bid.location
                    break

            # Update auction record
            cursor.execute("""
                UPDATE auctions 
                SET status = 'completed', 
                    initiator_cpu = %s, 
                    initiator_resource = %s, 
                    server_ip = %s, 
                    winner = %s, 
                    bid_price = %s, 
                    final_price = %s,
                    winner_location = %s
                WHERE workload_id = %s
            """, (
                self.client_cpu, 
                self.client_workload_type, 
                self.client_ip, 
                self.auction_result.winner, 
                self.auction_result.bid_price, 
                self.auction_result.final_price,
                winner_location,
                self.current_workload_id
            ))

            # Insert bids
            for bid in self.bids:
                bid_resource_type, bid_cpu_model = decode_resource_tagged_model(bid.cpu_model)
                cursor.execute("""
                    INSERT INTO bids (workload_id, bidder_ip, price, expected_kW, expected_time, cpu_model, resource_type, location)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    self.current_workload_id,
                    bid.server.address,
                    bid.price,
                    bid.expected_kW,
                    bid.expected_time,
                    bid_cpu_model,
                    bid_resource_type,
                    bid.location
                ))
            
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"❌ Error saving to CSV database: {e}")

        # Insert winner payment to ledger only when a winner exists.
        if self.bids:
            if self.fabric_ready:
                ledger_resp = finalize_auction_on_ledger(
                    self.loop,
                    self.cli,
                    self.org1_admin,
                    self.current_workload_id,
                    self.client_ip,
                )
                if ledger_resp:
                    try:
                        import json
                        # ledger_resp might be a dict or a string depending on the SDK version and response
                        # The hfc library returns the response payload.
                        resp_data = json.loads(ledger_resp)
                        self.auction_result.winner = resp_data["winner"]
                        self.auction_result.final_price = float(resp_data["final_price"])
                        self.auction_result.msg = f"✅ Verified by Blockchain: Winner {resp_data['winner']} pays {resp_data['final_price']} EC."
                    except Exception as je:
                        print(f"⚠️ Error parsing ledger response: {je}")
            else:
                print(f"⚠️ Skipping ledger finalization for {self.current_workload_id}: Blockchain not ready", flush=True)
            
            # Detailed logic logging for Auction result
            if self.auction_result.winner:
                logic_msg = (
                    f"⚖️ Vickrey Auction Finalized for {self.current_workload_id}: "
                    f"Winner {self.auction_result.winner} (Bid: {self.auction_result.bid_price} EC) "
                    f"pays the SECOND BEST price of {self.auction_result.final_price} EC."
                )
            else:
                logic_msg = f"❌ No winner for {self.current_workload_id} (No valid bids received)."
            self._log_to_db("Global Orchestrator", logic_msg)
        else:
            no_winner_msg = f"❌ No winner for {self.current_workload_id} (No bids received)."
            print(no_winner_msg)
            self._log_to_db("Global Orchestrator", no_winner_msg)

        end_msg = f"🏁 Auction {self.current_workload_id} Closed."
        print(end_msg)
        self._log_to_db("Global Orchestrator", end_msg)

        if ended_early:
            print(
                f"Auction ended for {self.current_workload_id} as all free nodes submitted bids.",
                flush=True,
            )
        print(f"Auction ended for {self.current_workload_id} :", self.auction_result)


    def _log_to_db(self, sender, message, level="INFO"):
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO orchestrator_logs (sender, message, level)
                VALUES (%s, %s, %s)
            """, (sender, message, level))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"❌ Failed to log to DB: {e}")

    def StartAuction(self, request, context):
        with self.lock:
            if self.auction_active:
                return test_pb2.Message(contents=f"❌ Auction already running for {self.current_workload_id}")

            if self.auction_timer is not None:
                self.auction_timer.cancel()
                self.auction_timer = None

            self.current_workload_id = request.workload_id
            self.client_ip = request.ip
            self.client_workload_type, _ = decode_resource_tagged_model(request.cpu_name)
            self.client_cpu = request.cpu_name # Keep the original tagged name for GetClientCpu
            self.client_time = request.time
            self.bids = []
            self.auction_active = True
            self.auction_result = None
            self.auction_start_time = time.time()

            # Create auction entry in CSV database
            try:
                conn = self._get_db_connection()
                cursor = conn.cursor()
                cursor.execute("INSERT INTO auctions (workload_id, status) VALUES (%s, %s)", (self.current_workload_id, 'active'))
                conn.commit()
                cursor.close()
                conn.close()
            except Exception as e:
                print(f"❌ Error creating auction in CSV database: {e}")

            msg = f"✅ Auction started for workload {self.current_workload_id} from {self.client_ip}"
            print(msg)
            self._log_to_db("Global Orchestrator", msg)
            
            # Publish to Blockchain
            if self.fabric_ready:
                self._log_to_db("Global Orchestrator", f"🔗 Publishing workload {self.current_workload_id} to Blockchain Ledger...")
                threading.Thread(
                    target=publish_workload_to_ledger,
                    args=(self.loop, self.cli, self.org1_admin, self.current_workload_id, self.client_workload_type, self.client_cpu, self.client_time),
                    daemon=True
                ).start()
            else:
                self._log_to_db("Global Orchestrator", f"⚠️ Blockchain not ready, skipping ledger publication for {self.current_workload_id}", level="WARNING")

            expected_nodes = sorted(self._get_required_nodes_locked())
            if not expected_nodes:
                msg_no_nodes = f"⚠️ No clusters of type {self.client_workload_type.upper()} are currently registered. Auction might time out without bids."
                print(msg_no_nodes, flush=True)
                self._log_to_db("Global Orchestrator", msg_no_nodes, level="WARNING")

            if expected_nodes:
                wait_msg = f"📣 Broadcasting auction {self.current_workload_id} to clusters: {expected_nodes}"
                print(wait_msg, flush=True)
                self._log_to_db("Global Orchestrator", wait_msg)
                
                # Trigger bidding ONLY on relevant clusters
                with self.cluster_lock:
                    clusters_to_trigger = [
                        c for c in self.active_clusters.values()
                        if c.cluster_type.lower() == self.client_workload_type.lower()
                        and c.status != "DOWN"
                    ]

                if not clusters_to_trigger:
                    msg_no_active = "⚠️ No active (UP) clusters of required type found to trigger."
                    print(msg_no_active, flush=True)
                    self._log_to_db("Global Orchestrator", msg_no_active, level="WARNING")

                for cluster in clusters_to_trigger:
                    trigger_msg = f"📡 Sending HTTP trigger to {cluster.cluster_id} at {cluster.orchestrator_ip}"
                    print(trigger_msg, flush=True)
                    self._log_to_db("Global Orchestrator", trigger_msg)
                    threading.Thread(
                        target=self._trigger_cluster_bidding,
                        args=(cluster, self.current_workload_id),
                        daemon=True
                    ).start()
            self.start_auction_timer()

            return test_pb2.Message(
                contents=(
                    f"Auction started for {self.current_workload_id} with ip: {self.client_ip}. "
                    f"Client workload execution estimation is {self.client_time} "
                    f"on {self.client_workload_type}: {self.client_cpu}"
                )
            )

    def _trigger_cluster_bidding(self, cluster, workload_id):
        url = f"http://{cluster.orchestrator_ip}:{cluster.port}/trigger_bidding/{workload_id}"
        try:
            resp = requests.post(url, timeout=5)
            if resp.status_code == 200:
                msg = f"✅ Triggered bidding on {cluster.cluster_id}"
                print(msg)
                self._log_to_db("Global Orchestrator", msg)
            else:
                msg = f"⚠️ Failed to trigger bidding on {cluster.cluster_id}: {resp.status_code}"
                print(msg)
                self._log_to_db("Global Orchestrator", msg, level="WARNING")
        except Exception as e:
            msg = f"❌ Error triggering cluster {cluster.cluster_id} at {cluster.orchestrator_ip}: {e}"
            print(msg)
            self._log_to_db("Global Orchestrator", msg, level="ERROR")


    def GetWorkloadHistory(self, request, context):
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor(dictionary=True)
            
            # Get auction details
            cursor.execute("SELECT * FROM auctions WHERE workload_id = %s", (request.workload_id,))
            auction = cursor.fetchone()
            
            if not auction:
                cursor.close()
                conn.close()
                return test_pb2.WorkloadHistory(workload_id=request.workload_id)
            
            # Get bids
            cursor.execute("SELECT * FROM bids WHERE workload_id = %s", (request.workload_id,))
            bids_rows = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
            return test_pb2.WorkloadHistory(
                workload_id=auction["workload_id"],
                initiator_cpu=auction.get("initiator_cpu") or "",
                server_ip=auction.get("server_ip") or "",
                initiator_location=auction.get("initiator_location") or "",
                bids=[
                    test_pb2.BidEntry(
                        price=bid["price"],
                        expected_kW=bid["expected_kW"],
                        expected_time=bid["expected_time"],
                        address=bid["bidder_ip"],
                        timestamp=bid["timestamp"].isoformat() if bid.get("timestamp") else "",
                        cpu=bid["cpu_model"],
                        location=bid["location"]
                    )
                    for bid in bids_rows
                ],
                winner=auction.get("winner") or "",
                bid_price=auction.get("bid_price") or 0,
                final_price=auction.get("final_price") or 0,
            )
        except Exception as e:
            print(f"❌ Error querying CSV database: {e}")
            return test_pb2.WorkloadHistory(workload_id=request.workload_id)

    def start_auction_timer(self):
        def schedule_check():
            self.auction_timer = threading.Timer(AUCTION_DURATION_SECONDS, end_auction_check)
            self.auction_timer.daemon = True
            self.auction_timer.start()

        def end_auction_check():
            with self.lock:
                if not self.auction_active:
                    return

                elapsed = time.time() - self.auction_start_time
                max_wait = AUCTION_DURATION_SECONDS * 3

                # CASE 1: No bids at all
                if len(self.bids) == 0:
                    # Close after the first duration window if no bids are received
                    if elapsed < AUCTION_DURATION_SECONDS:
                        msg = f"No bids yet for {self.current_workload_id}; waiting... (Elapsed: {elapsed:.1f}s)"
                        print(msg, flush=True)
                        self._log_to_db("Global Orchestrator", msg)
                        schedule_check()
                        return
                    else:
                        msg = f"❌ Auction {self.current_workload_id} timed out with NO BIDS after {elapsed:.1f}s."
                        print(msg)
                        self._log_to_db("Global Orchestrator", msg, level="ERROR")
                        self._finalize_auction_locked(ended_early=False)
                        return

                # CASE 2: At least one bid exists
                # We close immediately after the first duration window (45s) or if all expected bid are in.
                if self._all_required_bids_received_locked():
                    print(f"✅ All expected bids received for {self.current_workload_id}. Finalizing.")
                    self._finalize_auction_locked(ended_early=False)
                else:
                    if elapsed >= AUCTION_DURATION_SECONDS:
                         print(f"⌛ Auction time window ({AUCTION_DURATION_SECONDS}s) reached with {len(self.bids)} bids. Finalizing now.")
                         self._finalize_auction_locked(ended_early=False)
                    else:
                         # Still within first 45s window, check again soon
                         schedule_check()

        schedule_check()

    def GetClientCpu(self, request, context):
        with self.lock:
            remaining = 0
            if self.auction_active and self.auction_start_time:
                elapsed = time.time() - self.auction_start_time
                remaining = max(0, int(AUCTION_DURATION_SECONDS - elapsed))
            
            # Since self.client_cpu now preserves the original tag, we don't need to add it again
            tagged_model = self.client_cpu
            return test_pb2.CpuInfo(
                cpu=tagged_model, 
                time=self.client_time,
                remaining_seconds=remaining
            )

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
            msg = f"📥 Bid received for {self.current_workload_id} from {request.server.address} (Price: {request.price})"
            print(msg)
            self._log_to_db("Global Orchestrator", msg)

            # Record bid on blockchain
            insert_bid_to_ledger(
                self.loop,
                self.cli,
                self.org1_admin,
                self.current_workload_id,
                request.server.address,
                request.price
            )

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
  serve()
