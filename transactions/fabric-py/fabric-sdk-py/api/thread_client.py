import grpc
import test_pb2
import test_pb2_grpc

def returnClientInformation(workload_id : str):
    """
    Get the client cpu and time for given workload string
    """
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        client_info = stub.GetClientCpu(test_pb2.WorkloadRequest(workload_id=workload_id))

        return {
            "client_cpu": client_info.cpu,
            "client_time": client_info.time
        }

def submit(workload_id, ip, cpu_model, location, total_price, kW_execution, execution_time):
    """
    Each client sends a few bids, then polls until auction ends
    """
    # workloadID = test_pb2.WorkloadRequest(workload_id="test")

    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        # Send bid
        bid = test_pb2.Bid(
            price=float(total_price),
            expected_kW=float(kW_execution),
            expected_time=float(execution_time),
            server=test_pb2.IpAddr(address=ip),
            workload_id=workload_id,
            cpu_model=cpu_model,
            location=location
        )
        response = stub.receiveBid(bid)
        print(f"[Client {ip}] Sent bid with CPU {cpu_model} → {total_price}, Server: {response.contents}")

        # Poll until result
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

# def submit(workload_id : str):
#     threads = []
#     for i in range(1, 12):  # 11 clients
#         t = threading.Thread(target=client_task, args=(i,workload_id))
#         threads.append(t)
#         t.start()

#     for t in threads:
#         t.join()
