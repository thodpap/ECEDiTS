from concurrent import futures
import grpc
import logging
import time
import test_pb2
import test_pb2_grpc
import resources1
import reference_data as refdata
import threading
from pymongo import MongoClient
from datetime import datetime
import asyncio
from hfc.fabric import Client

# Ledger amounts are integers in example_cc. Bid prices are fractions of a
# USD, so raw rounding silently turned every payment into 0. All on-ledger
# transfers therefore use milli-USD units (T19 fix, documented).
LEDGER_SCALE = 1000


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


    # Prepare IP/balance pairs (50 bidder IPs: 10.0.0.2..10.0.0.51)
    all_args = []
    for i in range(2, 52):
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


def insert_to_ledger(loop, cli, admin, sender, receiver, amount_usd):
    """Transfer amount_usd between two ledger accounts, in milli-USD units."""
    units = round(amount_usd * LEDGER_SCALE)
    if units <= 0:
        return
    args = [f'{sender}', f'{receiver}', f'{units}']
    response = loop.run_until_complete(cli.chaincode_invoke(
                    requestor=admin,
                    channel_name='businesschannel',
                    peers=['peer0.org1.example.com'],
                    args=args,
                    cc_name='example_cc',
                    transient_map=None, # optional, for private data
                    wait_for_event=True, # for being sure chaincode invocation has been commited in the ledger, default is on tx event
                    ))
    print(f"✅ Invoke called for payment of {args[2]} ledger units "
          f"({amount_usd:.6f} USD) from {args[0]} to {args[1]}")


def query_balance(loop, cli, admin, addr):
    """Current ledger balance of `addr`, in USD (units / LEDGER_SCALE)."""
    response = loop.run_until_complete(cli.chaincode_query(
        requestor=admin,
        channel_name='businesschannel',
        peers=['peer0.org1.example.com'],
        cc_name='example_cc',
        args=[addr]
    ))
    return float(response) / LEDGER_SCALE


class apiServicer(test_pb2_grpc.firstApiServicer):

    def __init__(self):
        # self.db = resources1.read_route_guide_database()
        self.cli, self.org1_admin, self.loop = initiate_fabric()
        self.cfg = resources1.load_config()
        self.bids = []
        self.auction_active = False
        self.auction_result = None
        self.lock = threading.Lock()
        self.ip = '10.0.0.0'   # custodian account: holds escrow + slashed funds
        self.client_cpu = None
        self.client_time = None
        self.client_ip = None
        self.auction_mode = "price"
        self.max_waiting_time = 0.0
        self.deadline_s = 0.0
        self.max_budget = 0.0
        self.custom_weights = None

        # Centralized waiting-time registry: the orchestrator is the single
        # authority on which node is executing what and for how much longer.
        # node_schedule[ip] = {"workload_id", "start_ts", "estimated_end_ts"}
        # start_ts may lie in the future (winner queued behind its current job).
        self.node_schedule = {}

        # Confirmation / settlement state (T4/T18).
        self.pending_bids = []       # feasible bids, fallback pool for this auction
        self.bid_flags = {}          # addr -> validation flags for this auction
        self.confirm_timer = None
        self.report_timers = {}      # workload_id -> non-delivery Timer
        self.escrows = {}            # workload_id -> escrow record (incl. Bid proto)

        # MongoDB setup
        client = MongoClient("mongodb://localhost:27017/")
        self.mongo_db = client["auctionDB"]
        self.bids_collection = self.mongo_db["bids"]
        self.settlements_collection = self.mongo_db["settlements"]
        self.reputation_collection = self.mongo_db["reputation"]

        # Track workload IDs
        self.current_workload_id = None

    # ──────────────── waiting-time registry (callers must hold self.lock) ────────────────

    def _node_waiting_time(self, ip, now=None):
        """Seconds until `ip` finishes its current workload; 0.0 if idle.

        Expired entries (estimated end in the past) are lazily evicted, so a
        node whose completion report never arrived still returns to the idle
        pool once its estimate elapses.
        """
        now = time.time() if now is None else now
        entry = self.node_schedule.get(ip)
        if entry is None:
            return 0.0
        remaining = entry["estimated_end_ts"] - now
        if remaining <= 0:
            del self.node_schedule[ip]
            return 0.0
        return remaining

    def _node_status_proto(self, ip, now=None):
        """Build a NodeWaitingTime message for `ip` from the registry."""
        now = time.time() if now is None else now
        waiting = self._node_waiting_time(ip, now)
        entry = self.node_schedule.get(ip)
        if entry is None or waiting <= 0:
            return test_pb2.NodeWaitingTime(address=ip, busy=False, waiting_time_s=0.0, progress_pct=0.0)
        duration = entry["estimated_end_ts"] - entry["start_ts"]
        progress = 0.0
        if duration > 0:
            progress = (now - entry["start_ts"]) / duration * 100.0
        progress = min(max(progress, 0.0), 100.0)
        return test_pb2.NodeWaitingTime(
            address=ip,
            busy=True,
            workload_id=entry["workload_id"],
            waiting_time_s=waiting,
            progress_pct=progress,
        )

    def _register_execution(self, ip, workload_id, waiting_s, duration_s, now=None):
        """Mark `ip` busy: it starts `workload_id` after waiting_s and runs duration_s."""
        now = time.time() if now is None else now
        self.node_schedule[ip] = {
            "workload_id": workload_id,
            "start_ts": now + waiting_s,
            "estimated_end_ts": now + waiting_s + duration_s,
        }

    # ──────────────── reputation store (T18; callers must hold self.lock) ────────────────

    def _get_reputation(self, addr):
        doc = self.reputation_collection.find_one({"address": addr})
        return doc["value"] if doc else self.cfg["reputation"]["init"]

    def _set_reputation(self, addr, value):
        self.reputation_collection.update_one(
            {"address": addr},
            {"$set": {"value": value, "updated": datetime.utcnow()}},
            upsert=True)

    def _decay_all_reputations(self):
        """Per-auction-round decay toward neutral: the recovery path that lets
        barred nodes eventually re-qualify."""
        for doc in self.reputation_collection.find({}):
            self.reputation_collection.update_one(
                {"_id": doc["_id"]},
                {"$set": {"value": resources1.decay_reputation(doc["value"])}})

    # ──────────────── no-reference-runtime policy (T2) ────────────────

    def _reference_from_history(self, workload_id):
        """Fallback chain step 2: the median successful realized execution of
        this workload becomes the reference pair (cpu_model, duration)."""
        docs = list(self.settlements_collection.find({
            "workload_id": workload_id,
            "state": {"$in": ["SETTLED_HONEST", "SETTLED_PENALIZED"]},
            "exec_duration_s": {"$gt": 0.0},
        }))
        docs = [d for d in docs if d.get("cpu_model")]
        if not docs:
            return None
        docs.sort(key=lambda d: d["exec_duration_s"])
        median = docs[len(docs) // 2]
        return median["cpu_model"], str(median["exec_duration_s"])

    def StartAuction(self, request, context):
        with self.lock:
            if self.auction_active:
                return test_pb2.Message(contents=f"❌ Auction already running for {self.current_workload_id}")

            cpu_name, time_ref = request.cpu_name, request.time
            reference_note = ""
            if not cpu_name or not time_ref:
                # T2 policy: client value -> history median -> reject.
                hist = self._reference_from_history(request.workload_id)
                if hist is None:
                    return test_pb2.Message(contents=(
                        f"❌ Auction rejected: no reference runtime/hardware supplied "
                        f"and no execution history for {request.workload_id} "
                        f"(no-reference-runtime policy)"))
                cpu_name, time_ref = hist
                reference_note = " [reference from history]"
                print(f"ℹ️ No reference supplied; using historical median "
                      f"({cpu_name}, {time_ref}s) for {request.workload_id}")

            self.custom_weights = None
            if request.auction_mode == "weighted":
                w = (request.w_time, request.w_energy, request.w_co2, request.w_price)
                if abs(sum(w) - 1.0) > 1e-6:
                    return test_pb2.Message(contents=(
                        f"❌ Auction rejected: weighted mode needs w_time+w_energy+"
                        f"w_co2+w_price = 1, got {w}"))
                self.custom_weights = w

            self.current_workload_id = request.workload_id
            self.client_ip = request.ip
            self.client_cpu = cpu_name
            self.client_time = time_ref
            self.auction_mode = request.auction_mode or "price"
            self.max_waiting_time = request.max_waiting_time
            self.deadline_s = request.deadline_s
            self.max_budget = request.max_budget
            self.bids = []
            self.bid_flags = {}
            self.pending_bids = []
            self.auction_active = True
            self.auction_result = None

            print(f"✅ Auction started for workload {self.current_workload_id} from {self.client_ip} "
                  f"(mode={self.auction_mode}, max_waiting_time={self.max_waiting_time}s, "
                  f"deadline={self.deadline_s or 'off'}, budget={self.max_budget or 'off'})"
                  f"{reference_note}")
            print(f"Execution time for client was {self.client_time} on cpu: {self.client_cpu}")
            self.start_auction_timer()

            return test_pb2.Message(contents=(
                f"Auction started for {self.current_workload_id} (mode={self.auction_mode}, "
                f"max_waiting_time={self.max_waiting_time}, deadline={self.deadline_s}, "
                f"budget={self.max_budget}) with ip: {self.client_ip}. Client workload execution "
                f"estimation is {self.client_time} on cpu: {self.client_cpu}{reference_note}"))

    def GetWorkloadHistory(self, request, context):
        doc = self.bids_collection.find_one({"workload_id": request.workload_id})
        if not doc:
            return test_pb2.WorkloadHistory(workload_id=request.workload_id)

        return test_pb2.WorkloadHistory(
            workload_id=doc["workload_id"],
            initiator_cpu=doc["initiator_cpu"],
            server_ip=doc["server_ip"],
            initiator_location=doc["initiator_location"],
            bids=[
                test_pb2.BidEntry(
                    price=bid["price"],
                    expected_kW=bid["expected_kW"],
                    expected_time=bid["expected_time"],
                    address=bid["address"],
                    timestamp=bid["timestamp"].isoformat() if bid.get("timestamp") else "",
                    cpu=bid["cpu_model"],
                    location=bid["location"],
                    total_co2_g=bid.get("total_co2_g", 0.0),
                    operational_co2_g=bid.get("operational_co2_g", 0.0),
                    embodied_co2_g=bid.get("embodied_co2_g", 0.0),
                    pue=bid.get("pue", 0.0),
                    grid_intensity_gco2_per_kwh=bid.get("grid_intensity_gco2_per_kwh", 0.0),
                    it_energy_kwh=bid.get("it_energy_kwh", 0.0),
                    facility_energy_kwh=bid.get("facility_energy_kwh", 0.0),
                    electricity_price_per_kwh=bid.get("electricity_price_per_kwh", 0.0),
                    embodied_kg_total=bid.get("embodied_kg_total", 0.0),
                    waiting_time_s=bid.get("waiting_time_s", 0.0),
                )
                for bid in doc.get("bids", [])
            ],
            winner=doc["auction_result"]["winner"],
            bid_price=doc["auction_result"]["bid_price"],
            final_price=doc["auction_result"]["final_price"],
            auction_mode=doc.get("auction_mode", "price"),
            winner_total_co2_g=doc["auction_result"].get("winner_total_co2_g", 0.0),
            max_waiting_time=doc.get("max_waiting_time", 0.0),
            winner_expected_time=doc["auction_result"].get("winner_expected_time", 0.0),
            winner_waiting_time=doc["auction_result"].get("winner_waiting_time", 0.0),
        )

    # ──────────────── auction close, tentative winner, fallback (T4) ────────────────

    def _select_tentative_winner(self, now):
        """Rank the remaining feasible bids and start the confirmation window.
        Caller must hold self.lock."""
        if not self.pending_bids:
            self.auction_result = test_pb2.AuctionResult(
                winner="", bid_price=0, final_price=0, phase="unallocated",
                auction_mode=self.auction_mode,
                msg="Unallocated: no eligible bid confirmed")
            print(f"🚫 {self.current_workload_id}: unallocated (no candidates left)")
            return

        reputation = {b.server.address: self._get_reputation(b.server.address)
                      for b in self.pending_bids}
        result = resources1.determine_winner(
            self.pending_bids, method="auction", mode=self.auction_mode,
            auction_id=self.current_workload_id, reputation=reputation,
            weights=self.custom_weights)
        result.phase = "awaiting_confirmation"
        self.auction_result = result

        timeout = self.cfg["confirmation"]["timeout_s"]
        self.confirm_timer = threading.Timer(
            timeout, self._confirmation_expired,
            args=(self.current_workload_id, result.winner))
        self.confirm_timer.daemon = True
        self.confirm_timer.start()
        print(f"⏳ Tentative winner {result.winner} for {self.current_workload_id}; "
              f"awaiting confirmation ({timeout:.0f}s)")

    def _advance_fallback(self, reason):
        """Deterministic fallback: drop the failed tentative winner and re-rank.
        Caller must hold self.lock."""
        failed = self.auction_result.winner
        self.pending_bids = [b for b in self.pending_bids
                             if b.server.address != failed]
        print(f"↩️ Confirmation {reason} from {failed}; "
              f"{len(self.pending_bids)} fallback candidates remain")
        self._select_tentative_winner(time.time())

    def _confirmation_expired(self, workload_id, addr):
        with self.lock:
            if self.current_workload_id != workload_id:
                return
            res = self.auction_result
            if res is None or res.phase != "awaiting_confirmation" or res.winner != addr:
                return
            self._advance_fallback("timeout")

    def start_auction_timer(self):
        def end_auction():
            with self.lock:
                self.auction_active = False
                now = time.time()

                # Stamp every bid with the orchestrator's authoritative estimate
                # of how long its node stays busy — bidders never self-report this.
                for bid in self.bids:
                    bid.waiting_time_s = self._node_waiting_time(bid.server.address, now)

                # Feasibility (waiting / deadline / budget, T3) before ranking.
                self.pending_bids, rejected = resources1.filter_feasible(
                    self.bids, self.max_waiting_time, self.deadline_s, self.max_budget)

                # Population-level outlier audit flags (T17) — flagged, not rejected.
                for addr in resources1.flag_price_outliers(self.pending_bids):
                    self.bid_flags.setdefault(addr, []).append("price_outlier")

                # Reputation decay: one recovery step per auction round (T18).
                self._decay_all_reputations()

                # Save auction to MongoDB
                self.bids_collection.insert_one({
                    "workload_id": self.current_workload_id,
                    "initiator_cpu": self.client_cpu,
                    "server_ip": self.ip,
                    "initiator_location": self.client_time,
                    "auction_mode": self.auction_mode,
                    "max_waiting_time": self.max_waiting_time,
                    "deadline_s": self.deadline_s,
                    "max_budget": self.max_budget,
                    "reference_version": refdata.REFERENCE_VERSION,
                    "feasibility_rejected": rejected,
                    "validation_flags": {a: f for a, f in self.bid_flags.items()},
                    "bids": [
                        {
                            "price": bid.price,
                            "expected_kW": bid.expected_kW,
                            "expected_time": bid.expected_time,
                            "address": bid.server.address,
                            "timestamp": datetime.utcnow(),
                            "cpu_model": bid.cpu_model,
                            "location": bid.location,
                            "total_co2_g": bid.total_co2_g,
                            "operational_co2_g": bid.operational_co2_g,
                            "embodied_co2_g": bid.embodied_co2_g,
                            "pue": bid.pue,
                            "grid_intensity_gco2_per_kwh": bid.grid_intensity_gco2_per_kwh,
                            "it_energy_kwh": bid.it_energy_kwh,
                            "facility_energy_kwh": bid.facility_energy_kwh,
                            "electricity_price_per_kwh": bid.electricity_price_per_kwh,
                            "embodied_kg_total": bid.embodied_kg_total,
                            "waiting_time_s": bid.waiting_time_s,
                            "image_cached": bid.image_cached,
                            "image_size_bytes": bid.image_size_bytes,
                        }
                        for bid in self.bids
                    ],
                })

                # Tentative selection + confirmation window (T4). Payment and
                # busy-registration now happen at CONFIRMATION, not here.
                self._select_tentative_winner(now)

                # Record the (tentative) outcome on the auction document.
                self.bids_collection.update_one(
                    {"workload_id": self.current_workload_id,
                     "bids": {"$exists": True}},
                    {"$set": {"auction_result": {
                        "winner": self.auction_result.winner,
                        "bid_price": self.auction_result.bid_price,
                        "final_price": self.auction_result.final_price,
                        "auction_mode": self.auction_result.auction_mode,
                        "winner_total_co2_g": self.auction_result.winner_total_co2_g,
                        "winner_score": self.auction_result.winner_score,
                        "winner_expected_time": self.auction_result.winner_expected_time,
                        "winner_waiting_time": self.auction_result.winner_waiting_time,
                        "phase": self.auction_result.phase,
                    }}})

                print(f"Auction ended for {self.current_workload_id} (mode={self.auction_mode}):",
                      self.auction_result)

        timer = threading.Timer(90, end_auction)  # 90s — 50 nodes need headroom
        timer.start()

    # ──────────────── confirmation, escrow, settlement (T4/T18) ────────────────

    def _stake_ok(self, addr):
        """Stake gate at confirmation time (not per-bid: keeps Fabric calls
        single-threaded under the lock). Fail-open on ledger errors so ledger
        unavailability cannot deadlock allocation — documented limitation."""
        need = resources1.required_stake(self._get_reputation(addr))
        try:
            balance = query_balance(self.loop, self.cli, self.org1_admin, addr)
        except Exception as e:
            print(f"⚠️ Stake query failed for {addr} ({e}); proceeding fail-open")
            return True
        if balance < need:
            print(f"🚫 {addr} balance {balance:.3f} below required stake {need:.3f}")
            return False
        return True

    def ConfirmAward(self, request, context):
        with self.lock:
            res = self.auction_result
            if res is None or self.current_workload_id != request.workload_id:
                return test_pb2.ConfirmReply(
                    status="no_auction",
                    msg=f"No auction result for {request.workload_id}")
            if res.phase != "awaiting_confirmation":
                return test_pb2.ConfirmReply(
                    status="expired", msg=f"Allocation phase is {res.phase}")
            if request.address != res.winner:
                return test_pb2.ConfirmReply(
                    status="not_tentative_winner",
                    msg=f"Tentative winner is {res.winner}")

            if self.confirm_timer:
                self.confirm_timer.cancel()
                self.confirm_timer = None

            if not request.accept:
                self._advance_fallback("declined")
                return test_pb2.ConfirmReply(
                    status="declined", msg="Declined; fallback engaged")

            if not self._stake_ok(request.address):
                self._advance_fallback("stake_insufficient")
                return test_pb2.ConfirmReply(
                    status="declined",
                    msg="Stake below requirement; fallback engaged")

            winner_bid = next(b for b in self.pending_bids
                              if b.server.address == res.winner)
            now = time.time()

            # ESCROW (Tier A': custodian account 10.0.0.0 holds the funds).
            ledger_ok = True
            try:
                insert_to_ledger(self.loop, self.cli, self.org1_admin,
                                 self.client_ip, self.ip, res.final_price)
            except Exception as e:
                ledger_ok = False
                print(f"⚠️ Escrow ledger transfer failed: {e}")

            # The winner queues the new workload behind whatever it is still
            # executing: busy until now + waiting + execution.
            self._register_execution(
                res.winner, self.current_workload_id,
                res.winner_waiting_time, res.winner_expected_time, now)

            report_deadline_s = (self.cfg["settlement"]["report_deadline_x"]
                                 * res.winner_expected_time
                                 + res.winner_waiting_time)
            escrow = {
                "workload_id": self.current_workload_id,
                "address": res.winner,
                "client_ip": self.client_ip,
                "final_price": res.final_price,
                "bid": winner_bid,
                "state": "ESCROWED",
                "flags": self.bid_flags.get(res.winner, []),
                "escrow_ts": now,
                "report_deadline_ts": now + report_deadline_s,
                "ledger_ok": ledger_ok,
                "decision": None,
                "reputation": None,
                "exec_duration_s": 0.0,
            }
            self.escrows[self.current_workload_id] = escrow
            self.settlements_collection.insert_one({
                "workload_id": self.current_workload_id,
                "address": res.winner,
                "client_ip": self.client_ip,
                "state": "ESCROWED",
                "final_price": res.final_price,
                "bid_price": winner_bid.price,
                "expected_time": winner_bid.expected_time,
                "cpu_model": winner_bid.cpu_model,
                "location": winner_bid.location,
                "flags": escrow["flags"],
                "reference_version": refdata.REFERENCE_VERSION,
                "escrow_ts": datetime.utcnow(),
                "report_deadline_s": report_deadline_s,
                "ledger_ok": ledger_ok,
                "exec_duration_s": 0.0,
            })

            timer = threading.Timer(report_deadline_s,
                                    self._report_deadline_expired,
                                    args=(self.current_workload_id,))
            timer.daemon = True
            timer.start()
            self.report_timers[self.current_workload_id] = timer

            res.phase = "confirmed"
            print(f"🔒 {res.winner} confirmed {self.current_workload_id}; "
                  f"escrowed {res.final_price:.6f}, report due in {report_deadline_s:.0f}s")
            return test_pb2.ConfirmReply(
                status="confirmed", final_price=res.final_price,
                msg=f"Escrowed {res.final_price:.6f}; submit the execution report "
                    f"within {report_deadline_s:.0f}s")

    def _apply_settlement(self, escrow, decision, exec_duration_s=0.0):
        """Move money (custodian model), update reputation, free the node,
        persist. Caller must hold self.lock."""
        addr = escrow["address"]
        wid = escrow["workload_id"]

        try:
            if decision["pay_node"] > 0:
                insert_to_ledger(self.loop, self.cli, self.org1_admin,
                                 self.ip, addr, decision["pay_node"])
            if decision["refund_client"] > 0:
                insert_to_ledger(self.loop, self.cli, self.org1_admin,
                                 self.ip, escrow["client_ip"], decision["refund_client"])
            if decision["slash"] > 0:
                insert_to_ledger(self.loop, self.cli, self.org1_admin,
                                 addr, self.ip, decision["slash"])
        except Exception as e:
            print(f"⚠️ Settlement ledger transfer failed for {wid}: {e}")

        rep_new = resources1.update_reputation(
            self._get_reputation(addr), decision["abs_delta"])
        self._set_reputation(addr, rep_new)

        entry = self.node_schedule.get(addr)
        if entry and entry["workload_id"] == wid:
            del self.node_schedule[addr]

        escrow["state"] = decision["state"]
        escrow["decision"] = decision
        escrow["reputation"] = rep_new
        escrow["exec_duration_s"] = exec_duration_s

        self.settlements_collection.update_one(
            {"workload_id": wid, "address": addr, "state": "ESCROWED"},
            {"$set": {
                "state": decision["state"],
                "pay_node": decision["pay_node"],
                "refund_client": decision["refund_client"],
                "slash": decision["slash"],
                "treasury": decision["treasury"],
                "delta_cost": decision["delta_cost"],
                "delta_time": decision["delta_time"],
                "energy_verified": decision["energy_verified"],
                "reputation": rep_new,
                "exec_duration_s": exec_duration_s,
                "settled_ts": datetime.utcnow(),
            }})
        print(f"⚖️ Settlement {wid}: {decision['state']} "
              f"(pay {decision['pay_node']:.6f}, refund {decision['refund_client']:.6f}, "
              f"slash {decision['slash']:.6f}, rep→{rep_new:.4f})")
        return rep_new

    def _report_deadline_expired(self, workload_id):
        with self.lock:
            escrow = self.escrows.get(workload_id)
            if not escrow or escrow["state"] != "ESCROWED":
                return
            print(f"⏰ Non-delivery: no execution report for {workload_id} "
                  f"from {escrow['address']} within the deadline")
            decision = resources1.settle_non_delivery(
                escrow["bid"], escrow["final_price"])
            self._apply_settlement(escrow, decision)
            self.report_timers.pop(workload_id, None)

    def SubmitExecutionReport(self, request, context):
        with self.lock:
            escrow = self.escrows.get(request.workload_id)
            if escrow is None:
                return test_pb2.SettlementResult(
                    workload_id=request.workload_id, state="NONE",
                    msg="No escrow for this workload")
            if escrow["address"] != request.address:
                return test_pb2.SettlementResult(
                    workload_id=request.workload_id, state="NONE",
                    msg=f"Report from {request.address} but winner is {escrow['address']}")
            if escrow["state"] != "ESCROWED":
                d = escrow["decision"] or {}
                return test_pb2.SettlementResult(
                    workload_id=request.workload_id, address=request.address,
                    state=escrow["state"],
                    paid_to_node=d.get("pay_node", 0.0),
                    refund_client=d.get("refund_client", 0.0),
                    slash=d.get("slash", 0.0),
                    reputation=escrow.get("reputation") or 0.0,
                    msg="Already settled")

            timer = self.report_timers.pop(request.workload_id, None)
            if timer:
                timer.cancel()

            decision = resources1.reconcile(
                escrow["bid"], request, escrow["final_price"])
            rep_new = self._apply_settlement(escrow, decision,
                                             request.exec_duration_s)
            return test_pb2.SettlementResult(
                workload_id=request.workload_id,
                address=request.address,
                state=decision["state"],
                paid_to_node=decision["pay_node"],
                refund_client=decision["refund_client"],
                slash=decision["slash"],
                delta_cost=decision["delta_cost"],
                delta_time=decision["delta_time"],
                reputation=rep_new,
                energy_verified=decision["energy_verified"],
                msg=f"Settled as {decision['state']}")

    def GetSettlement(self, request, context):
        with self.lock:
            escrow = self.escrows.get(request.workload_id)
            if escrow is None:
                return test_pb2.SettlementResult(
                    workload_id=request.workload_id, state="NONE",
                    msg="No settlement for this workload")
            d = escrow["decision"] or {}
            return test_pb2.SettlementResult(
                workload_id=request.workload_id,
                address=escrow["address"],
                state=escrow["state"],
                paid_to_node=d.get("pay_node", 0.0),
                refund_client=d.get("refund_client", 0.0),
                slash=d.get("slash", 0.0),
                delta_cost=d.get("delta_cost", 0.0),
                delta_time=d.get("delta_time", 0.0),
                reputation=escrow.get("reputation") or 0.0,
                energy_verified=d.get("energy_verified", False),
                msg=f"State {escrow['state']}")

    def GetClientCpu(self, request, context):
        return test_pb2.CpuInfo(cpu=self.client_cpu, time=self.client_time)

    def GetNodeWaitingTime(self, request, context):
        with self.lock:
            return self._node_status_proto(request.address)

    def ListNodeWaitingTimes(self, request, context):
        with self.lock:
            now = time.time()
            # Snapshot keys first: _node_waiting_time evicts expired entries.
            nodes = [self._node_status_proto(ip, now) for ip in list(self.node_schedule.keys())]
            return test_pb2.NodeWaitingTimeList(nodes=[n for n in nodes if n.busy])

    def ReportWorkloadComplete(self, request, context):
        with self.lock:
            entry = self.node_schedule.get(request.address)
            if entry is None:
                return test_pb2.Message(contents=f"ℹ️ {request.address} had no tracked workload")
            if request.workload_id and entry["workload_id"] != request.workload_id:
                return test_pb2.Message(
                    contents=f"❌ {request.address} is tracked for {entry['workload_id']}, "
                             f"not {request.workload_id}; ignoring")
            del self.node_schedule[request.address]
            print(f"🏁 {request.address} finished {entry['workload_id']}; node is idle again")
            return test_pb2.Message(contents=f"✅ {request.address} marked idle (finished {entry['workload_id']})")

    def SeedNodeSchedule(self, request, context):
        """Experiment helper: mark a node as already executing a workload that is
        `completion_pct`% done, i.e. still busy for total*(1-pct/100) seconds."""
        with self.lock:
            pct = min(max(request.completion_pct, 0.0), 100.0)
            duration = max(request.total_duration_s, 0.0)
            elapsed = duration * pct / 100.0
            now = time.time()
            self.node_schedule[request.address] = {
                "workload_id": request.workload_id or "seeded",
                "start_ts": now - elapsed,
                "estimated_end_ts": now - elapsed + duration,
            }
            remaining = max(duration - elapsed, 0.0)
            print(f"🌱 Seeded {request.address}: {pct:.0f}% through "
                  f"{request.workload_id or 'seeded'} ({remaining:.1f}s remaining)")
            return test_pb2.Message(
                contents=f"Seeded {request.address} at {pct:.1f}% "
                         f"({remaining:.1f}s remaining of {duration:.1f}s)")

    def ResetNodeSchedule(self, request, context):
        with self.lock:
            n = len(self.node_schedule)
            self.node_schedule.clear()
            return test_pb2.Message(contents=f"Cleared {n} schedule entries")

    def receiveBid(self, request, context):
        with self.lock:
            if not self.auction_active:
                return test_pb2.Message(contents="❌ No active auction. Please wait for StartAuction.")

            if request.workload_id != self.current_workload_id:
                return test_pb2.Message(contents=f"❌ Invalid workload ID. Expected {self.current_workload_id}, got {request.workload_id}")

            addr = request.server.address
            # One bid per node per auction: duplicate/replay rejection (T17).
            if any(b.server.address == addr for b in self.bids):
                return test_pb2.Message(
                    contents=f"❌ Duplicate bid from {addr} rejected "
                             f"(one bid per node per auction)")

            # Reputation eligibility gate (T18).
            rep = self._get_reputation(addr)
            if not resources1.reputation_eligible(rep):
                return test_pb2.Message(
                    contents=f"❌ Bid rejected: reputation {rep:.3f} exceeds the "
                             f"eligibility bar (repeated inaccurate delivery)")

            # L1: internal arithmetic consistency (T17) — reject on failure.
            ok, reasons = resources1.verify_bid_consistency(request)
            if not ok:
                print(f"🚫 L1 reject {addr}: {reasons}")
                return test_pb2.Message(
                    contents="❌ Bid rejected (L1 consistency): " + "; ".join(reasons))

            # L2: reference plausibility (T17) — reject on constant/runtime
            # mismatch, flag-only for power band and unknown scores.
            ok, reasons, flags = resources1.verify_bid_plausibility(
                request, self.client_cpu, self.client_time)
            if not ok:
                print(f"🚫 L2 reject {addr}: {reasons}")
                return test_pb2.Message(
                    contents="❌ Bid rejected (L2 plausibility): " + "; ".join(reasons))
            if flags:
                self.bid_flags[addr] = flags

            self.bids.append(request)
            print(f"📥 Bid accepted for {self.current_workload_id} from {addr}"
                  + (f" (flags: {flags})" if flags else ""))
            return test_pb2.Message(
                contents=f"✅ Bid accepted [ref {refdata.REFERENCE_VERSION}]"
                         + (f" flags={flags}" if flags else ""))

    def GetAuctionResult(self, request, context):
        with self.lock:
            if self.auction_result is None:
                return test_pb2.AuctionResult(
                    winner="", bid_price=0, final_price=0, phase="pending",
                    msg="Auction still running"
                )

            res = self.auction_result
            if res.phase == "awaiting_confirmation" and request.address == res.winner:
                msg = (f"🏆 Tentative winner of {self.current_workload_id}: confirm via "
                       f"ConfirmAward within {self.cfg['confirmation']['timeout_s']:.0f}s "
                       f"(you pay nothing; client escrows {res.final_price})")
            elif res.phase == "unallocated":
                msg = res.msg
            elif request.address == res.winner:
                msg = (f"🎉 You won the auction for {self.current_workload_id}! "
                       f"Your bid was {res.bid_price}, the client escrowed {res.final_price}; "
                       f"submit your execution report after running")
            else:
                msg = (f"You lost {self.current_workload_id}. Winner is {res.winner} "
                       f"with bid {res.bid_price}, settles at {res.final_price} "
                       f"[phase {res.phase}]")
            return test_pb2.AuctionResult(
                winner=res.winner,
                bid_price=res.bid_price,
                final_price=res.final_price,
                auction_mode=res.auction_mode,
                winner_total_co2_g=res.winner_total_co2_g,
                winner_score=res.winner_score,
                winner_expected_time=res.winner_expected_time,
                winner_waiting_time=res.winner_waiting_time,
                phase=res.phase,
                msg=msg,
            )


def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=64))
    test_pb2_grpc.add_firstApiServicer_to_server(
        apiServicer(), server
    )
    server.add_insecure_port("[::]:50051")
    server.start()
    server.wait_for_termination()

if __name__ == "__main__":
    logging.basicConfig()
    serve()
