"""gRPC client helpers for the orchestrator's centralized waiting-time registry.

The orchestrator (server.py) is the single authority on which node is currently
executing a workload and for how much longer. These helpers let the FastAPI
shim (api.py), the workers, and the experiment harnesses query and maintain
that registry.
"""
import grpc
import test_pb2
import test_pb2_grpc

ORCHESTRATOR = "localhost:50051"


def _node_to_dict(n):
    return {
        "address": n.address,
        "busy": n.busy,
        "workload_id": n.workload_id,
        "waiting_time_s": n.waiting_time_s,
        "progress_pct": n.progress_pct,
    }


def get_waiting_time(ip: str):
    """Estimated seconds until `ip` finishes its current workload (0 if idle)."""
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        node = stub.GetNodeWaitingTime(test_pb2.IpAddr(address=ip))
        return _node_to_dict(node)


def list_waiting_times():
    """All nodes the orchestrator currently tracks as busy."""
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        resp = stub.ListNodeWaitingTimes(test_pb2.Empty())
        return {"nodes": [_node_to_dict(n) for n in resp.nodes]}


def report_complete(ip: str, workload_id: str):
    """Called by a winner once its workload finished, freeing the node."""
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        resp = stub.ReportWorkloadComplete(
            test_pb2.WorkloadCompleteNotice(address=ip, workload_id=workload_id))
        return resp.contents


def seed_busy(ip: str, workload_id: str, total_duration_s: float, completion_pct: float):
    """Experiment helper: mark `ip` as already `completion_pct`% through a
    workload whose full execution takes `total_duration_s` seconds."""
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        resp = stub.SeedNodeSchedule(test_pb2.SeedBusyRequest(
            address=ip,
            workload_id=workload_id,
            total_duration_s=float(total_duration_s),
            completion_pct=float(completion_pct),
        ))
        return resp.contents


def reset_schedule():
    """Experiment helper: wipe every busy entry from the registry."""
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        resp = stub.ResetNodeSchedule(test_pb2.Empty())
        return resp.contents
