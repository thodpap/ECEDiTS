import grpc
import test_pb2
import test_pb2_grpc
import threading
import time
import random

def client_task(client_id):
    """
    Each client sends a few bids, then polls until auction ends
    """
    ip = f"10.0.0.{client_id}"
    # workloadID = test_pb2.WorkloadRequest(workload_id="test")

    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        # Send 3 random bids
        for price in [random.randint(500, 1500) for _ in range(3)]:
            bid = test_pb2.Bid(price=price, server=test_pb2.IpAddr(address=ip), workload_id="test")
            response = stub.receiveBid(bid)
            print(f"[Client {client_id} | {ip}] Sent bid {price}, Server: {response.contents}")
            time.sleep(random.uniform(0.5, 2))  # random delay between bids

        # Poll for result
        while True:
            time.sleep(5)  # check every 5 seconds
            result = stub.GetAuctionResult(test_pb2.IpAddr(address=ip))
            if result.msg != "Auction still running":
                print(f"[Client {client_id} | {ip}] RESULT: {result.msg}")
                break

def run():
    threads = []
    for i in range(1, 12):  # 11 clients
        t = threading.Thread(target=client_task, args=(i,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

if __name__ == "__main__":
    run()
