from fastapi import FastAPI, HTTPException
import uvicorn
import client  # <-- import the functions above
import startAuction_client
import thread_client
import verifyPayment

app = FastAPI()


@app.get("/history/{workload_id}")
def get_history(workload_id : str):
    result = client.get_history(workload_id)
    return result

@app.get("/startAuction/{workload_id}")
def start_auction(workload_id : str, cpu_name : str, time: str, ip: str, workload_type: str = "cpu"):
    normalized_type = workload_type.strip().lower()
    if normalized_type not in {"cpu", "gpu"}:
        raise HTTPException(status_code=400, detail="workload_type must be 'cpu' or 'gpu'")

    # Keep proto compatibility by embedding the requested execution type in cpu_name.
    tagged_model = f"GPU::{cpu_name}" if normalized_type == "gpu" else f"CPU::{cpu_name}"
    result = startAuction_client.start_auction(workload_id, tagged_model, time, ip)
    # TODO : make server return json to us
    return result

@app.get("/workloadInformation/{workload_id}")
def getWorkloadInformation(workload_id : str):
    result = thread_client.returnClientInformation(workload_id)
    return result

@app.get("/submitBids/{workload_id}")
def submit_bids(workload_id : str, ip: str, cpu_model, location, total_price, watts_execution, execution_time):
    result = thread_client.submit(workload_id, ip, cpu_model, location, total_price, watts_execution, execution_time)
    if isinstance(result, str) and result.startswith("❌"):
         raise HTTPException(status_code=400, detail=result)
    return result

@app.get("/getBalances")
def checkWinner():
    lines = []
    for i in range (0, 12):
        lines.append(verifyPayment.verify_payment(f"10.0.0.{i}"))
    return "\n".join(lines)



if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=3000)
