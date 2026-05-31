from fastapi import FastAPI, HTTPException
import uvicorn
import client  # <-- import the functions above
import startAuction_client
import thread_client
import verifyPayment
import listClusters_client
import csv_db as db
from datetime import datetime
import os

app = FastAPI()

# No longer using DB_CONFIG for CSV database
DB_DIR = os.getenv("DB_DIR", "./db_data")

def get_db_connection():
    return db.connect()

@app.get("/history/{workload_id}")
def get_history(workload_id : str):
    result = client.get_history(workload_id)
    return result

@app.get("/clusters")
def get_clusters():
    try:
        print("[API] Fetching clusters via gRPC...", flush=True)
        result = listClusters_client.list_clusters()
        return result
    except Exception as e:
        print(f"[API] Error in get_clusters: {e}", flush=True)
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/clusters/{cluster_id}/workers")
def get_cluster_workers(cluster_id: str):
    try:
        print(f"[API] Fetching workers for cluster {cluster_id}...", flush=True)
        clusters = listClusters_client.list_clusters()
        cluster = next((c for c in clusters if c['cluster_id'] == cluster_id), None)
        if not cluster:
            raise HTTPException(status_code=404, detail="Cluster not found")
        
        orchestrator_url = f"http://{cluster['orchestrator_ip']}:{cluster['port']}/workers"
        import requests
        resp = requests.get(orchestrator_url, timeout=5)
        return resp.json()
    except HTTPException as he:
        raise he
    except Exception as e:
        print(f"[API] Error in get_cluster_workers: {e}", flush=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch workers from cluster: {e}")

@app.get("/auctions")
def get_auctions(limit: int = 10):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM auctions ORDER BY start_time DESC LIMIT %s", (limit,))
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/logs")
def post_log(sender: str, message: str, level: str = "INFO"):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO orchestrator_logs (sender, message, level)
            VALUES (%s, %s, %s)
        """, (sender, message, level))
        conn.commit()
        cursor.close()
        conn.close()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/logs")
def get_logs(limit: int = 50):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM orchestrator_logs ORDER BY timestamp DESC LIMIT %s", (limit,))
        results = cursor.fetchall()
        
        for row in results:
            if isinstance(row['timestamp'], datetime):
                row['timestamp'] = row['timestamp'].isoformat()
                
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/bids/{workload_id}")
def get_bids(workload_id: str):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM bids WHERE workload_id = %s", (workload_id,))
        results = cursor.fetchall()
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/evaluations")
def report_evaluation(workload_id: str, cluster_id: str, worker_url: str, model: str, price: float, expected_watts: float, expected_time: float):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO evaluations (workload_id, cluster_id, worker_url, model, price, expected_watts, expected_time)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (workload_id, cluster_id, worker_url, model, round(price, 2), expected_watts, expected_time))
        conn.commit()
        cursor.close()
        conn.close()
        return {"status": "ok"}
    except Exception as e:
        print(f"[API] Error in report_evaluation: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/evaluations")
def get_evaluations(workload_id: str = None, limit: int = 100):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if workload_id:
            cursor.execute("SELECT * FROM evaluations WHERE workload_id = %s ORDER BY timestamp DESC", (workload_id,))
        else:
            cursor.execute("SELECT * FROM evaluations ORDER BY timestamp DESC LIMIT %s", (limit,))
        results = cursor.fetchall()
        
        for row in results:
            if isinstance(row['timestamp'], datetime):
                row['timestamp'] = row['timestamp'].isoformat()
                
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        print(f"[API] Error in get_evaluations: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/telemetry")
def get_telemetry():
    try:
        print("[API] Fetching telemetry from DB...", flush=True)
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM global_telemetry ORDER BY timestamp DESC LIMIT 100")
        results = cursor.fetchall()
        
        # Convert datetime objects to strings for JSON serialization
        for row in results:
            for key, value in row.items():
                if isinstance(value, datetime):
                    row[key] = value.isoformat()
        
        cursor.close()
        conn.close()
        return results
    except Exception as e:
        print(f"[API] Error in get_telemetry: {e}", flush=True)
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/active-auction")
def get_active_auction():
    try:
        import requests
        # We query the gRPC server indirectly or look at CSV database for 'active'
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM auctions WHERE status = 'active' LIMIT 1")
        active = cursor.fetchone()
        
        if not active:
            return {"active": False}
        
        # Get bids for this active auction
        cursor.execute("SELECT * FROM bids WHERE workload_id = %s", (active['workload_id'],))
        bids = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        def to_iso(val):
            if isinstance(val, datetime):
                return val.isoformat()
            return val

        return {
            "active": True,
            "workload_id": active['workload_id'],
            "start_time": to_iso(active.get('start_time')),
            "bids": bids
        }
    except Exception as e:
        print(f"[API] Error in get_active_auction: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/startAuction/{workload_id}")
def start_auction(workload_id : str, cpu_name : str, time: str, memory: str, ip: str, workload_type: str = "cpu", workload_name: str = ""):
    try:
        normalized_type = workload_type.strip().lower()
        if normalized_type not in {"cpu", "gpu"}:
            raise HTTPException(status_code=400, detail="workload_type must be 'cpu' or 'gpu'")

        print(f"[API] Starting auction for {workload_id} ({normalized_type}) with {memory}MB memory and workload {workload_name}...", flush=True)
        # Keep proto compatibility by embedding the requested execution type in cpu_name.
        tagged_model = f"GPU::{cpu_name}" if normalized_type == "gpu" else f"CPU::{cpu_name}"
        result = startAuction_client.start_auction(workload_id, tagged_model, time, memory, ip, workload_name)
        return {"message": result}
    except Exception as e:
        print(f"[API] Error in start_auction: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/workloadInformation/{workload_id}")
def getWorkloadInformation(workload_id : str):
    try:
        result = thread_client.returnClientInformation(workload_id)
        return result
    except Exception as e:
        print(f"[API] Error in getWorkloadInformation: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/submitBids/{workload_id}")
def submit_bids(workload_id : str, ip: str, cpu_model: str, location: str, total_price: float, watts_execution: float, execution_time: float, expected_memory: float = 0.0):
    try:
        result = client.submit_bid(workload_id, ip, cpu_model, location, total_price, watts_execution, execution_time, expected_memory)
        if result.startswith("❌"):
            raise HTTPException(status_code=400, detail=result)
        return {"status": "ok", "message": result}
    except HTTPException as he:
        raise he
    except Exception as e:
        print(f"[API] Error in submit_bids: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/getBalances")
def checkWinner():
    lines = []
    for i in range (0, 12):
        lines.append(verifyPayment.verify_payment(f"10.0.0.{i}"))
    return "\n".join(lines)


@app.post("/workload-completion")
def report_completion(workload_id: str, actual_watts: float, actual_time: float, actual_memory: float = 0.0):
    """
    Called by worker nodes upon completion to report actual metrics.
    Calculates errors and updates the global orchestrator's CSV record.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # 1. Get the auction and the winning bid info
        cursor.execute("SELECT * FROM auctions WHERE workload_id = %s", (workload_id,))
        auction = cursor.fetchone()
        if not auction:
            raise HTTPException(status_code=404, detail="Auction not found")
        
        winner_ip = auction.get('winner')
        if not winner_ip:
            raise HTTPException(status_code=400, detail="Auction has no winner recorded")

        cursor.execute("SELECT * FROM bids WHERE workload_id = %s AND bidder_ip = %s", (workload_id, winner_ip))
        bid = cursor.fetchone()
        if not bid:
            # Fallback to general auction metrics if bid missing
            predicted_watts = 0.0
            predicted_time = 0.0
            predicted_memory = 0.0
        else:
            predicted_watts = float(bid.get('expected_watts', 0))
            predicted_time = float(bid.get('expected_time', 0))
            predicted_memory = float(bid.get('expected_memory', 0))

        # 2. Calculate Energy (Wh)
        # Wh = (Watts * Seconds) / 3600
        predicted_wh = (predicted_watts * predicted_time) / 3600.0
        actual_wh = (actual_watts * actual_time) / 3600.0
        
        # 3. Calculate Errors (%)
        # Using abs error as per paper Eq. 24
        time_error = 0.0
        if predicted_time > 0:
            time_error = abs(actual_time - predicted_time) / predicted_time * 100.0
            
        energy_error = 0.0
        if predicted_wh > 0:
            energy_error = abs(actual_wh - predicted_wh) / predicted_wh * 100.0

        memory_error = 0.0
        if predicted_memory > 0:
            memory_error = abs(actual_memory - predicted_memory) / predicted_memory * 100.0

        # 4. Update the auctions record with detailed telemetry
        cursor.execute("""
            UPDATE auctions 
            SET status = 'executed',
                predicted_time_s = %s,
                actual_time_s = %s,
                time_error_pct = %s,
                predicted_wh = %s,
                actual_wh = %s,
                energy_error_pct = %s,
                actual_avg_watts = %s,
                predicted_memory_mb = %s,
                actual_memory_mb = %s,
                memory_error_pct = %s
            WHERE workload_id = %s
        """, (
            round(predicted_time, 2),
            round(actual_time, 2),
            round(time_error, 2),
            round(predicted_wh, 4),
            round(actual_wh, 4),
            round(energy_error, 2),
            round(actual_watts, 2),
            round(predicted_memory, 2),
            round(actual_memory, 2),
            round(memory_error, 2),
            workload_id
        ))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        print(f"📊 [TELEMETRY] Workload {workload_id} reported: {actual_wh:.4f} Wh in {actual_time:.2f}s (Energy Error: {energy_error:.2f}%)")
        return {
            "status": "ok",
            "workload_id": workload_id,
            "predicted_wh": predicted_wh,
            "actual_wh": actual_wh,
            "energy_error_pct": energy_error,
            "time_error_pct": time_error
        }
    except Exception as e:
        print(f"[API] Error in report_completion: {e}", flush=True)
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":

    uvicorn.run(app, host="0.0.0.0", port=3000)
