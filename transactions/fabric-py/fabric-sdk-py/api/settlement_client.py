"""gRPC client helpers for execution reports and settlements (T18).

The auction winner calls submit_execution_report() after run_workload; the
orchestrator reconciles the realized telemetry against the winning bid and
settles the escrow. get_settlement() lets the client/UI inspect the outcome.
"""

import grpc
import test_pb2
import test_pb2_grpc

ORCHESTRATOR = "localhost:50051"


def _settlement_to_dict(s):
    return {
        "workload_id": s.workload_id,
        "address": s.address,
        "state": s.state,
        "paid_to_node": s.paid_to_node,
        "refund_client": s.refund_client,
        "slash": s.slash,
        "delta_cost": s.delta_cost,
        "delta_time": s.delta_time,
        "reputation": s.reputation,
        "energy_verified": s.energy_verified,
        "msg": s.msg,
    }


def submit_execution_report(workload_id, ip, exec_duration_s, exit_code,
                            rapl_energy_kwh=None, marginal_energy_kwh=None,
                            cpu_total_ns=0, online_cpus=0,
                            image_cached=False, image_size_bytes=0,
                            pull_duration_s=0.0):
    """Submit the winner's execution evidence. rapl_energy_kwh=None means no
    trusted energy counter was available (energy_available=False -> the
    settlement is marked energy-unverified and reconciles on time)."""
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        report = test_pb2.ExecutionReport(
            workload_id=workload_id,
            address=ip,
            exec_duration_s=float(exec_duration_s),
            exit_code=int(exit_code) if exit_code is not None else 1,
            energy_available=rapl_energy_kwh is not None,
            rapl_energy_kwh=float(rapl_energy_kwh or 0.0),
            marginal_energy_kwh=float(marginal_energy_kwh or 0.0),
            cpu_total_ns=int(cpu_total_ns or 0),
            online_cpus=int(online_cpus or 0),
            image_cached=bool(image_cached),
            image_size_bytes=int(image_size_bytes or 0),
            pull_duration_s=float(pull_duration_s or 0.0),
        )
        return _settlement_to_dict(stub.SubmitExecutionReport(report))


def get_settlement(workload_id):
    with grpc.insecure_channel(ORCHESTRATOR) as channel:
        stub = test_pb2_grpc.firstApiStub(channel)
        return _settlement_to_dict(stub.GetSettlement(
            test_pb2.WorkloadRequest(workload_id=workload_id)))
