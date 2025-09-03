import grpc
import test_pb2
import test_pb2_grpc

def run():
    # Connect to the gRPC server
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        # Call StartAuction with a workload_id
        workload_id = "test"
        response = stub.StartAuction(test_pb2.AuctionRequest(workload_id=workload_id))

        print("Server response:", response.contents)


if __name__ == "__main__":
    run()
