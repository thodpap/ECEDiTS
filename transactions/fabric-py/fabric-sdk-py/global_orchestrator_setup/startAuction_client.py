import grpc
import test_pb2
import test_pb2_grpc

def start_auction(workload_id : str, cpu_name : str, time: str, memory: str, ip: str, workload_name: str = ""):
    # Connect to the gRPC server
    with grpc.insecure_channel("127.0.0.1:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        # Call StartAuction with a workload_id
        # workload_id = "test"
        response = stub.StartAuction(test_pb2.AuctionRequest(
            workload_id=workload_id, 
            cpu_name=cpu_name, 
            time=time, 
            ip=ip, 
            memory=memory,
            workload_name=workload_name
        ))

        # print("Server response:", response.contents)
        return response.contents

# if __name__ == "__main__":
#     run()
