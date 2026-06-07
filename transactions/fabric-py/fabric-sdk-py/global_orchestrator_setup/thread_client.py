import grpc
import time
import os
import test_pb2
import test_pb2_grpc


AUCTION_RESULT_TIMEOUT_SECONDS = int(os.getenv("AUCTION_RESULT_TIMEOUT_SECONDS", "3600"))

def returnClientInformation(workload_id : str):
    """
    Get the client cpu and time for given workload string
    """
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        client_info = stub.GetClientCpu(test_pb2.WorkloadRequest(workload_id=workload_id))

        raw_model = client_info.cpu or ""
        workload_type = "cpu"
        client_model = raw_model

        if raw_model.startswith("GPU::"):
            workload_type = "gpu"
            client_model = raw_model.replace("GPU::", "", 1)
        elif raw_model.startswith("CPU::"):
            workload_type = "cpu"
            client_model = raw_model.replace("CPU::", "", 1)

        raw_time = client_info.time or ""
        client_time = raw_time
        p_val = 0.5
        if "|" in raw_time:
            parts = raw_time.split("|")
            client_time = parts[0]
            try:
                p_val = float(parts[1])
            except ValueError:
                p_val = 0.5

        return {
            "client_cpu": client_model,
            "client_time": client_time,
            "client_memory": client_info.memory,
            "workload_type": workload_type,
            "remaining_seconds": client_info.remaining_seconds,
            "workload_name": client_info.workload_name,
            "p_value": p_val
        }

def submit(workload_id, ip, cpu_model, location, total_price, watts_execution, execution_time, expected_memory=0.0):
    """
    Each client sends a few bids, then polls until auction ends
    """
    # workloadID = test_pb2.WorkloadRequest(workload_id="test")

    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        # Send bid
        bid = test_pb2.Bid(
            price=float(total_price),
            expected_watts=float(watts_execution),
            expected_time=float(execution_time),
            expected_memory=float(expected_memory),
            server=test_pb2.IpAddr(address=ip),
            workload_id=workload_id,
            cpu_model=cpu_model,
            location=location
        )
        response = stub.receiveBid(bid)
        print(f"[Client {ip}] Sent bid with CPU {cpu_model} → {total_price}, Server: {response.contents}")

        if response.contents != "✅ Bid accepted":
            return {
                "bid_price": total_price,
                "cpu_model": cpu_model,
                "server_response": response.contents,
                "ip": ip,
                "information": f"{ip} bid rejected",
                "auction_result": {
                    "winner": "",
                    "final_price": 0,
                    "msg": response.contents,
                },
            }

        # Poll until result
        deadline = time.time() + AUCTION_RESULT_TIMEOUT_SECONDS
        while True:
            result = stub.GetAuctionResult(test_pb2.IpAddr(address=ip))
            if result.msg != "Auction still running":
                return {
                    "bid_price": total_price,
                    "cpu_model": cpu_model,
                    "server_response": response.contents,
                    "ip": ip,
                    "information": f"{ip} will run the workload",
                    "auction_result": {
                        "winner": result.winner,
                        "final_price": result.final_price,
                        "msg": result.msg
                    }
                }

            if time.time() > deadline:
                return {
                    "bid_price": total_price,
                    "cpu_model": cpu_model,
                    "server_response": response.contents,
                    "ip": ip,
                    "information": f"{ip} timed out waiting for auction result",
                    "auction_result": {
                        "winner": "",
                        "final_price": 0,
                        "msg": "Timed out waiting for auction result",
                    },
                }

            time.sleep(1)

# def submit(workload_id : str):
#     threads = []
#     for i in range(1, 12):  # 11 clients
#         t = threading.Thread(target=client_task, args=(i,workload_id))
#         threads.append(t)
#         t.start()

#     for t in threads:
#         t.join()
