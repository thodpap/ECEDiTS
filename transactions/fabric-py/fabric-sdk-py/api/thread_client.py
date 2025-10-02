import grpc
import test_pb2
import test_pb2_grpc
import threading
import time
import random
from find_price import find_price

def submit(workload_id : str, cpu: str, ip: str, location: str):
    """
    Each client sends a few bids, then polls until auction ends
    """
    # workloadID = test_pb2.WorkloadRequest(workload_id="test")

    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        client_info = stub.GetClientCpu(test_pb2.WorkloadRequest(workload_id=workload_id))

        # print(f"Client's cpu is : {client_info.cpu} and time is {client_info.time}")

        # Find price from external function
        price = find_price(cpu, client_info.cpu, client_info.time, location)

        # Send bid
        bid = test_pb2.Bid(
            price=price,
            server=test_pb2.IpAddr(address=ip),
            workload_id=workload_id,
            cpu_model=cpu,
            location=location
        )
        response = stub.receiveBid(bid)
        print(f"[Client {ip}] Sent bid with CPU {cpu} → {price}, Server: {response.contents}")

        # Poll until result
        while True:
            result = stub.GetAuctionResult(test_pb2.IpAddr(address=ip))
            if result.msg != "Auction still running":
                return {
                    "bid_price": price,
                    "cpu_model": cpu,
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
