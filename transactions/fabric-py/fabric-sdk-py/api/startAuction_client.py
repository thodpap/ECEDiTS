import grpc
import test_pb2
import test_pb2_grpc

def start_auction(workload_id : str, cpu_name : str, time: str, ip: str,
                  auction_mode: str = "price", max_waiting_time: float = 0.0,
                  deadline_s: float = 0.0, max_budget: float = 0.0,
                  w_time: float = 0.0, w_energy: float = 0.0,
                  w_co2: float = 0.0, w_price: float = 0.0):
    """cpu_name/time may be empty: the orchestrator then applies the
    no-reference-runtime policy (history median, else rejection — T2).
    deadline_s/max_budget <= 0 disable those feasibility filters (T3).
    The w_* vector is used only with auction_mode="weighted" (T16)."""
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        response = stub.StartAuction(test_pb2.AuctionRequest(
            workload_id=workload_id,
            cpu_name=cpu_name,
            time=time,
            ip=ip,
            auction_mode=auction_mode,
            max_waiting_time=float(max_waiting_time),
            deadline_s=float(deadline_s),
            max_budget=float(max_budget),
            w_time=float(w_time),
            w_energy=float(w_energy),
            w_co2=float(w_co2),
            w_price=float(w_price),
        ))
        return response.contents
