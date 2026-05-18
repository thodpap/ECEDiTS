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
        
        return {
            "active": True,
            "workload_id": active['workload_id'],
            "start_time": active['start_time'].isoformat() if active['start_time'] else None,
            "bids": bids
        }
    except Exception as e:
        print(f"[API] Error in get_active_auction: {e}", flush=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/startAuction/{workload_id}")
def start_auction(workload_id : str, cpu_name : str, time: str, ip: str, workload_type: str = "cpu"):
    try:
        normalized_type = workload_type.strip().lower()
        if normalized_type not in {"cpu", "gpu"}:
            raise HTTPException(status_code=400, detail="workload_type must be 'cpu' or 'gpu'")

        print(f"[API] Starting auction for {workload_id} ({normalized_type})...", flush=True)
        # Keep proto compatibility by embedding the requested execution type in cpu_name.
        tagged_model = f"GPU::{cpu_name}" if normalized_type == "gpu" else f"CPU::{cpu_name}"
        result = startAuction_client.start_auction(workload_id, tagged_model, time, ip)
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
def submit_bids(workload_id : str, ip: str, cpu_model: str, location: str, total_price: float, watts_execution: float, execution_time: float):
    try:
        result = client.submit_bid(workload_id, ip, cpu_model, location, total_price, watts_execution, execution_time)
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



if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=3000)
