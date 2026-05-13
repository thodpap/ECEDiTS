import csv_db as db
import os
import time
import requests
import socket
import grpc
import test_pb2
import test_pb2_grpc
from fastapi import FastAPI, HTTPException, BackgroundTasks
import uvicorn
from datetime import datetime
from find_price import find_price
import asyncio
import threading
from hfc.fabric import Client

app = FastAPI()

# No longer using DB_CONFIG for CSV database
DB_DIR = os.getenv("DB_DIR", "./db_data")

def get_db_connection():
    return db.connect()

FASTAPI_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:3000")
GRPC_SERVER_URL = os.getenv("GRPC_SERVER_URL", "global_orchestrator:50051")
WORKER_HOSTS = os.getenv("WORKER_HOSTS", "http://worker_1:8001").split(",")
CLUSTER_TYPE = os.getenv("CLUSTER_TYPE", "cpu").lower()
CLUSTER_ID = os.getenv("CLUSTER_ID", f"{CLUSTER_TYPE}_cluster_{socket.gethostname()}")

# Blockchain state
fabric_cli = None
fabric_admin = None
fabric_loop = None
fabric_ready = False
fabric_lock = threading.Lock() # To prevent concurrent access to the same loop

processed_workloads = set() # Track workloads we've already bid on

def discovery_polling_task():
    """Continuously poll for new auctions if we haven't bid on them yet."""
    print(f"[{CLUSTER_ID}] Starting background discovery polling task...", flush=True)
    while True:
        try:
            # 1. Fetch auctions from Global Orchestrator
            resp = requests.get(f"{FASTAPI_URL}/auctions?limit=5", timeout=5).json()
            for auction in resp:
                workload_id = auction['workload_id']
                status = auction['status']
                
                if status == 'active' and workload_id not in processed_workloads:
                    print(f"🔍 [Discovery] Found new active auction: {workload_id}. Triggering bid process...", flush=True)
                    perform_bidding(workload_id)
        except Exception as e:
            # Silent fail for polling to avoid log spam
            pass
        time.sleep(10)

def initiate_fabric(loop):
    # Note: Using the copied fixtures path
    cli = Client(net_profile="test/fixtures/network.json")
    org1_admin = cli.get_user('org1.example.com', 'Admin')
    
    # We don't need to create channel or join here if Global already did it,
    # but we need the channel object in the client.
    cli.new_channel('businesschannel')
    
    return cli, org1_admin, loop

def _init_fabric_async():
    global fabric_cli, fabric_admin, fabric_loop, fabric_ready
    print(f"[{CLUSTER_ID}] Starting background Blockchain Fabric initialization...", flush=True)
    try:
        fabric_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(fabric_loop)
        
        fabric_cli, fabric_admin, _ = initiate_fabric(fabric_loop)
        fabric_ready = True
        print(f"✅ [{CLUSTER_ID}] Blockchain Fabric initialized", flush=True)
        try:
            log_to_global(f"✅ Blockchain Fabric initialized and ready on {CLUSTER_ID}")
        except:
            pass
    except Exception as e:
        print(f"⚠️ [{CLUSTER_ID}] Blockchain Fabric init failed: {e}", flush=True)
        try:
            log_to_global(f"⚠️ Blockchain Fabric init failed on {CLUSTER_ID}: {e}", "WARNING")
        except:
            pass

def register_with_global():
    while True:
        print(f"[Orchestrator] Registering cluster {CLUSTER_ID} with Global Orchestrator...")
        try:
            # Get our own IP - in docker it's usually the hostname
            my_ip = socket.gethostbyname(socket.gethostname())
            
            with grpc.insecure_channel(GRPC_SERVER_URL) as channel:
                stub = test_pb2_grpc.firstApiStub(channel)
                info = test_pb2.ClusterInfo(
                    cluster_id=CLUSTER_ID,
                    cluster_type=CLUSTER_TYPE,
                    orchestrator_ip=my_ip,
                    port=8000
                )
                resp = stub.RegisterCluster(info)
                print(f"[Orchestrator] Registration Result: {resp.contents}")
        except Exception as e:
            print(f"[Orchestrator] Registration failed: {e}. Will retry in 10s...")
            time.sleep(10)
            continue
        
        # Heartbeat every 30 seconds
        time.sleep(30)

@app.on_event("startup")
async def startup_event():
    # Start registration and Fabric init in separate threads
    import threading
    threading.Thread(target=register_with_global, daemon=True).start()
    threading.Thread(target=_init_fabric_async, daemon=True).start()
    threading.Thread(target=discovery_polling_task, daemon=True).start()

@app.get("/")
def read_root():
    return {"message": "Local Orchestrator is running", "cluster_type": "CPU"}

@app.post("/log_task")
def log_task(workload_id: str, worker_ip: str, status: str):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO task_logs (workload_id, worker_ip, status)
            VALUES (%s, %s, %s)
        """, (workload_id, worker_ip, status))
        conn.commit()
        cursor.close()
        conn.close()
        return {"message": "Task logged successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/tasks")
def get_tasks():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM task_logs ORDER BY timestamp DESC LIMIT 100")
        tasks = cursor.fetchall()
        cursor.close()
        conn.close()
        return tasks
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/workers")
def get_workers():
    workers = []
    for w_host in WORKER_HOSTS:
        try:
            w_resp = requests.get(f"{w_host}/status", timeout=2).json()
            workers.append({
                "url": w_host,
                "status": w_resp.get("status", "unknown"),
                "model": w_resp.get("cpu_model", "unknown"),
                "location": w_resp.get("location", "unknown")
            })
        except Exception as e:
            workers.append({
                "url": w_host,
                "status": "offline",
                "error": str(e)
            })
    return workers

@app.post("/log_metrics_history")
def log_metrics_history(workload_id: str, watts: float, temp: float, cores_used: float, cpu_util: float, mem_util: float):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO workload_metrics_history (workload_id, watts, temp, cores_used, cpu_util, mem_util)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (workload_id, watts, temp, cores_used, cpu_util, mem_util))
        conn.commit()
        cursor.close()
        conn.close()
        return {"message": "History metrics logged successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/log_averages")
def log_averages(workload_id: str, avg_watts: float, avg_temp: float, avg_cores: float, duration: float):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            REPLACE INTO workload_averages (workload_id, avg_watts, avg_temp, avg_cores, duration)
            VALUES (%s, %s, %s, %s, %s)
        """, (workload_id, avg_watts, avg_temp, avg_cores, duration))
        conn.commit()
        cursor.close()
        conn.close()
        return {"message": "Averages logged successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def log_to_global(message, level="INFO"):
    print(f"[{CLUSTER_ID}] {message}")
    try:
        requests.post(f"{FASTAPI_URL}/logs", params={
            "sender": CLUSTER_ID,
            "message": message,
            "level": level
        }, timeout=2)
    except Exception as e:
        print(f"Failed to send log to global: {e}")

def perform_bidding(workload_id: str):
    if workload_id in processed_workloads:
        return
    
    log_to_global(f"🎬 Starting bidding process for {workload_id}...")
    print(f"[{CLUSTER_ID}] 🎬 Starting bidding process for {workload_id}...")
    try:
        # 1. Fetch workload info
        workload_type = "cpu"
        client_cpu_model = ""
        client_time = ""
        remaining_seconds = 45 # Default

        if fabric_ready:
            try:
                log_to_global(f"🔗 Fetching workload {workload_id} details from Blockchain...")
                print(f"[{CLUSTER_ID}] 🔗 Querying Blockchain for {workload_id}...")
                with fabric_lock:
                    # Add a timeout to the blockchain query to prevent hanging
                    coro = fabric_cli.chaincode_query(
                        requestor=fabric_admin,
                        channel_name='businesschannel',
                        peers=['peer0.org1.example.com'],
                        fcn='getWorkload',
                        args=[workload_id],
                        cc_name='example_cc'
                    )
                    response = fabric_loop.run_until_complete(asyncio.wait_for(coro, timeout=10))
                
                if response:
                    details = response.decode('utf-8').split('|')
                    workload_type = details[0].lower()
                    client_cpu_model = details[1]
                    client_time = details[2]
                    log_to_global(f"✅ Data fetched from Blockchain: {workload_type.upper()}, Model: {client_cpu_model}")
                    print(f"[{CLUSTER_ID}] ✅ Blockchain Data: {workload_type}, {client_cpu_model}")
                    
                    # Also fetch remaining time from Global via REST (since blockchain doesn't store timers)
                    try:
                        resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{workload_id}", timeout=5).json()
                        remaining_seconds = resp.get("remaining_seconds", 45)
                    except:
                        pass
                else:
                    log_to_global(f"⚠️ Workload {workload_id} not found on Blockchain, falling back to REST", "WARNING")
                    print(f"[{CLUSTER_ID}] ⚠️ Workload not on Blockchain, falling back to REST...")
                    resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{workload_id}", timeout=5).json()
                    workload_type = resp.get("workload_type", "cpu").lower()
                    client_cpu_model = resp["client_cpu"]
                    client_time = resp["client_time"]
                    remaining_seconds = resp.get("remaining_seconds", 45)
            except Exception as e:
                log_to_global(f"❌ Blockchain query failed: {e}, falling back to REST", "ERROR")
                print(f"[{CLUSTER_ID}] ❌ Blockchain query failed: {e}. Falling back to REST...")
                try:
                    resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{workload_id}", timeout=5).json()
                    workload_type = resp.get("workload_type", "cpu").lower()
                    client_cpu_model = resp["client_cpu"]
                    client_time = resp["client_time"]
                    remaining_seconds = resp.get("remaining_seconds", 45)
                except Exception as rest_e:
                    log_to_global(f"❌ REST fallback also failed: {rest_e}", "ERROR")
                    processed_workloads.add(workload_id)
                    return
        else:
            print(f"[{CLUSTER_ID}] ⚠️ Blockchain not ready, using REST for {workload_id}...")
            try:
                resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{workload_id}", timeout=5).json()
                workload_type = resp.get("workload_type", "cpu").lower()
                client_cpu_model = resp["client_cpu"]
                client_time = resp["client_time"]
                remaining_seconds = resp.get("remaining_seconds", 45)
            except Exception as e:
                log_to_global(f"❌ Failed to fetch workload info via REST: {e}", "ERROR")
                processed_workloads.add(workload_id)
                return

        # STRICT TYPE CHECK
        if workload_type != CLUSTER_TYPE:
            log_to_global(f"🚫 Workload {workload_id} requires {workload_type.upper()}, but I am a {CLUSTER_TYPE.upper()} cluster. STOPPING calculation.")
            print(f"[{CLUSTER_ID}] 🚫 Type mismatch: {workload_type} vs {CLUSTER_TYPE}. Stopping.")
            processed_workloads.add(workload_id)
            return
        
        deadline_time = time.time() + remaining_seconds
        log_to_global(f"⏳ Auction Deadline in {remaining_seconds}s. Starting evaluations...")

        # 2. Ping workers and evaluate each one
        free_workers = []
        log_to_global(f"🔍 [Step 1/3] Evaluating local workers for {workload_id}...")
        
        for w_host in WORKER_HOSTS:
            # CHECK DEADLINE
            time_left = deadline_time - time.time()
            if time_left < 5 and free_workers:
                log_to_global(f"⚠️ [TIMEOUT PREVENTED] Only {time_left:.1f}s left! Stopping worker evaluations to submit best bid now.")
                break

            try:
                log_to_global(f"📡 Checking status of worker: {w_host}")
                w_resp = requests.get(f"{w_host}/status", timeout=10).json()
                status = w_resp.get("status", "unknown")
                if status == "free":
                    cpu_model = w_resp.get("cpu_model", "Unknown CPU")
                    log_to_global(f"🟢 [OLLAMA] Worker {w_host} is FREE. Starting heavy Ollama calculation for {cpu_model}...")
                    start_calc = time.time()
                    total_price, kW_execution, execution_time = find_price(cpu_model, client_cpu_model, client_time, w_resp["location"])
                    calc_duration = time.time() - start_calc
                    
                    log_to_global(f"✅ [OLLAMA] Calculation complete in {calc_duration:.1f}s using {cpu_model} (Worker: {w_host})")
                    
                    eval_msg = (
                        f"📊 Result for {w_host} ({cpu_model}): "
                        f"Price: {total_price:.2f} EC, "
                        f"Power: {kW_execution:.2f}kW, "
                        f"Time: {execution_time:.1f}s"
                    )
                    log_to_global(eval_msg)

                    # Report evaluation to Global central table
                    try:
                        requests.post(f"{FASTAPI_URL}/evaluations", params={
                            "workload_id": workload_id,
                            "cluster_id": CLUSTER_ID,
                            "worker_url": w_host,
                            "model": w_resp["cpu_model"],
                            "price": total_price,
                            "expected_kW": kW_execution,
                            "expected_time": execution_time
                        }, timeout=5)
                    except Exception as e:
                        print(f"Failed to report evaluation to global: {e}")

                    free_workers.append({
                        "url": w_host,
                        "cpu_model": w_resp["cpu_model"],
                        "location": w_resp["location"],
                        "total_price": total_price,
                        "kW_execution": kW_execution,
                        "execution_time": execution_time
                    })
                else:
                    log_to_global(f"⏭️ Worker {w_host} is BUSY, skipping.")
            except Exception as e:
                log_to_global(f"⚠️ Failed to reach worker {w_host}: {e}", "WARNING")
                continue

        if not free_workers:
            log_to_global(f"No free workers available in cluster to handle {workload_id}")
            processed_workloads.add(workload_id)
            return

        # 3. Select the best (lowest) bid
        best_worker = min(free_workers, key=lambda x: x["total_price"])
        log_to_global(f"🎯 [Step 2/3] Selected best worker: {best_worker['url']} (Price: {best_worker['total_price']})")

        # 4. Submit SINGLE bid for the cluster
        my_ip = socket.gethostbyname(socket.gethostname())
        
        if fabric_ready:
            log_to_global(f"📝 [Step 3/3] Recording cluster bid on Blockchain for {workload_id}...")
            try:
                with fabric_lock:
                    fabric_loop.run_until_complete(fabric_cli.chaincode_invoke(
                        requestor=fabric_admin,
                        channel_name='businesschannel',
                        peers=['peer0.org1.example.com'],
                        fcn='recordBid',
                        args=[workload_id, my_ip, str(best_worker['total_price'])],
                        cc_name='example_cc',
                        wait_for_event=True
                    ))
                log_to_global("✅ Bid successfully recorded on Blockchain")
            except Exception as e:
                log_to_global(f"❌ Failed to record bid on Blockchain: {e}", "ERROR")
                processed_workloads.add(workload_id)
                return
        else:
            log_to_global(f"🚫 [REJECTED] Bidding failed: Blockchain not ready. Strict blockchain bidding enforced.", "ERROR")
            processed_workloads.add(workload_id)
            return

        # 5. Handle auction result
        # We now poll the Global Orchestrator for results, but the bidding MUST have happened on ledger
        log_to_global(f"⌛ Bid submitted to Ledger. Waiting for auction finalization...")
        
        # For simplicity in this demo, we'll wait 60s (typical duration) then check result.
        time.sleep(remaining_seconds + 5)
        
        try:
            with grpc.insecure_channel(GRPC_SERVER_URL) as channel:
                stub = test_pb2_grpc.firstApiStub(channel)
                result = stub.GetAuctionResult(test_pb2.IpAddr(address=my_ip))
                if result.winner == my_ip:
                    log_to_global(f"🏆 Cluster WON {workload_id}! Final price: {result.final_price} EC. Dispatching to {best_worker['url']}")
                    requests.post(f"{best_worker['url']}/run_workload/{workload_id}")
                else:
                    log_to_global(f"📉 Cluster LOST auction for {workload_id}. Winner: {result.winner}")
        except Exception as e:
            log_to_global(f"❌ Error fetching auction result: {e}", "ERROR")
        
        processed_workloads.add(workload_id)

    except Exception as e:
        log_to_global(f"Critical error in bidding process: {e}", "ERROR")

@app.post("/trigger_bidding/{workload_id}")
def trigger_bidding(workload_id: str, background_tasks: BackgroundTasks):
    print(f"📡 [HTTP] Received bidding trigger for workload {workload_id}", flush=True)
    background_tasks.add_task(perform_bidding, workload_id)
    return {"message": f"Bidding process for {workload_id} initiated"}

@app.get("/telemetry")
def get_telemetry(since: str = None):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if since:
            cursor.execute("SELECT * FROM workload_metrics_history WHERE timestamp > %s", (since,))
        else:
            cursor.execute("SELECT * FROM workload_metrics_history ORDER BY timestamp DESC LIMIT 500")
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
