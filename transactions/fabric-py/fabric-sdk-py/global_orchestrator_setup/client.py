# import logging

import grpc
import test_pb2
import test_pb2_grpc
import json
# import resources1

# import time

def client_send_bid(stub, price, ip):
    bid = test_pb2.Bid(price=price, server=test_pb2.IpAddr(address=ip))
    response = stub.receiveBid(bid)
    print(f"Sent bid: {price} from {ip} | Server response: {response.contents}")

def getFeature(stub, addr):
    transaction = stub.GetTransaction(addr)
    if not transaction.senderAddr:
        print("Server returned incomplete transaction")
        return
    if transaction.senderAddr:
        print(f"Found transaction: {transaction.senderAddr} sent {transaction.amount} to {transaction.recepientAddr}")
    else:
        print("Found no transaction")

def listFeatures(stub, addr):
    for transaction in stub.ListTransactions(addr):
        print(f"Found transaction: {transaction.senderAddr} sent {transaction.amount} to {transaction.recepientAddr}")

def client_get_transaction(stub):
    getFeature(stub, test_pb2.WalletAddr(addr="0xfce4560"))

def client_list_transaction(stub):
    listFeatures(stub, test_pb2.WalletAddr(addr="0xfce4560"))

# def client_send_bid(stub):
#     stub.receiveBid(test_pb2.Bid(price=1000, server=test_pb2.IpAddr(address="192.168.1.1")))

# def fetch_history(stub, workload_id):
#     response = stub.GetWorkloadHistory(test_pb2.WorkloadRequest(workload_id=workload_id))
#     ret = f"\n=== Workload {response.workload_id} ===\n"
#     ret += f"Initiator is {response.server_ip}\n"
#     for bid in response.bids:
#         ret += f"Bid {bid.price} from {bid.address} at {bid.timestamp} on cpu {bid.cpu} at location {bid.location}\n"
#         ret += f"\t Expected time is {bid.expected_time} and expected Watts are {bid.expected_watts}"
#     ret += f"Winner: {response.winner}, Paid: {response.final_price}\n"
#     return response

def fetch_history(stub, workload_id):
    response = stub.GetWorkloadHistory(test_pb2.WorkloadRequest(workload_id=workload_id))

    # Convert the response into a clean Python dictionary
    result = {
        "workload_id": response.workload_id,
        "initiator": response.server_ip,
        "bids": [
            {
                "price": bid.price,
                "address": bid.address,
                "timestamp": bid.timestamp,
                "cpu": bid.cpu,
                "location": bid.location,
                "expected_time": bid.expected_time,
                "expected_watts": bid.expected_watts,
                "expected_memory": bid.expected_memory
            }
            for bid in response.bids
        ],
        "winner": response.winner,
        "final_price": response.final_price,
    }

    # Convert to a pretty JSON string
    pretty_json = json.dumps(result, indent=2)

    return result


def submit_bid(workload_id, ip, cpu_model, location, price, expected_watts, expected_time, expected_memory=0.0):
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        bid = test_pb2.Bid(
            workload_id=workload_id,
            price=round(float(price), 2),
            expected_watts=float(expected_watts),
            expected_time=float(expected_time),
            expected_memory=float(expected_memory),
            server=test_pb2.IpAddr(address=ip),
            cpu_model=cpu_model,
            location=location
        )
        response = stub.receiveBid(bid)
        return response.contents

def get_history(workload_id : str):
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        # Example bids (price, ip)
        # bids = [
        #     (1000, "192.168.1.1"),
        #     (1500, "192.168.1.2"),
        #     (1200, "192.168.1.3"),
        #     (2000, "192.168.1.4"),
        #     (1800, "192.168.1.5"),
        # ]

        # # Send each bid with small delay
        # for price, ip in bids:
        #     client_send_bid(stub, price, ip)
        #     time.sleep(1)  # optional delay to simulate real bidding

        # response = ""
        # while(True):
        #     time.sleep(10)
        #     response = stub.GetAuctionResult(test_pb2.IpAddr(address="192.168.1.1"))
        #     if response.contents != "Auction still running":
        #         break
        
        # print(response.contents)
        return fetch_history(stub, workload_id)
        # fetch_history(stub, "test2")


# if __name__ == "__main__":
#     logging.basicConfig()
#     run()