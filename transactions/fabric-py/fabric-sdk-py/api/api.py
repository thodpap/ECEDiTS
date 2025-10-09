from fastapi import FastAPI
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
def start_auction(workload_id : str, cpu_name : str, time: str, ip: str):
    result = startAuction_client.start_auction(workload_id, cpu_name, time, ip)
    # TODO : make server return json to us
    return result

@app.get("/workloadInformation/{workload_id}")
def getWorkloadInformation(workload_id : str):
    result = thread_client.returnClientInformation(workload_id)
    return result

@app.get("/submitBids/{workload_id}")
def submit_bids(workload_id : str, ip: str, cpu_model, location, total_price, kW_execution, execution_time):
    result = thread_client.submit(workload_id, ip, cpu_model, location, total_price, kW_execution, execution_time)
    return result

@app.get("/getBalances")
def checkWinner():
    result = ""
    for i in range (0, 12):
        result += verifyPayment.verify_payment(f"10.0.0.{i}")
    return result



if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=3000)
