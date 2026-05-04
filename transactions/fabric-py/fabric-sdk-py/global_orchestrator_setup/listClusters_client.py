import grpc
import test_pb2
import test_pb2_grpc

def list_clusters():
    # Connect to the gRPC server
    try:
        with grpc.insecure_channel("127.0.0.1:50051") as channel:
            stub = test_pb2_grpc.firstApiStub(channel)

            # Call ListClusters with a timeout
            response = stub.ListClusters(test_pb2.Empty(), timeout=5)

            clusters = []
            for cluster in response.clusters:
                clusters.append({
                    "cluster_id": cluster.cluster_id,
                    "cluster_type": cluster.cluster_type,
                    "orchestrator_ip": cluster.orchestrator_ip,
                    "port": cluster.port,
                    "status": cluster.status
                })
            return clusters
    except grpc.RpcError as e:
        print(f"gRPC error in list_clusters: {e.code()} - {e.details()}")
        raise Exception(f"gRPC failed: {e.details()}")
    except Exception as e:
        print(f"Unexpected error in list_clusters: {e}")
        raise e
