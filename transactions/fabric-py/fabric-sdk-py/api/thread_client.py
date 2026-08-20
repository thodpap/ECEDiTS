import time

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

def submit(workload_id, ip, cpu_model, location, total_price, kW_execution, execution_time,
           total_co2_g=0.0, operational_co2_g=0.0, embodied_co2_g=0.0,
           pue=0.0, grid_intensity_gco2_per_kwh=0.0,
           it_energy_kwh=0.0, facility_energy_kwh=0.0,
           electricity_price_per_kwh=0.0, embodied_kg_total=0.0,
           image_cached=False, image_size_bytes=0):
    """
    Submit a bid carrying monetary, CO2, and transfer fields, then poll until
    the allocation is FINAL: with winner confirmation (T4) an auction result
    is binding only once its phase reaches "confirmed" (or "unallocated" if
    the confirmation chain exhausts). If this node becomes the tentative
    winner it confirms via ConfirmAward — the worker only bids while idle and
    is still inside this polling loop, so availability re-checks trivially.
    """
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = test_pb2_grpc.firstApiStub(channel)

        bid = test_pb2.Bid(
            price=float(total_price),
            expected_kW=float(kW_execution),
            expected_time=float(execution_time),
            server=test_pb2.IpAddr(address=ip),
            workload_id=workload_id,
            cpu_model=cpu_model,
            location=location,
            total_co2_g=float(total_co2_g),
            operational_co2_g=float(operational_co2_g),
            embodied_co2_g=float(embodied_co2_g),
            pue=float(pue),
            grid_intensity_gco2_per_kwh=float(grid_intensity_gco2_per_kwh),
            it_energy_kwh=float(it_energy_kwh),
            facility_energy_kwh=float(facility_energy_kwh),
            electricity_price_per_kwh=float(electricity_price_per_kwh),
            embodied_kg_total=float(embodied_kg_total),
            image_cached=bool(image_cached),
            image_size_bytes=int(image_size_bytes),
        )
        response = stub.receiveBid(bid)
        print(f"[Client {ip}] Sent bid CPU={cpu_model} loc={location} "
              f"price={total_price} co2={total_co2_g}g → {response.contents}")

        confirm_sent = False
        while True:
            result = stub.GetAuctionResult(test_pb2.IpAddr(address=ip))
            phase = result.phase or "pending"

            if phase == "pending":
                time.sleep(1.0)  # avoid busy-spin against the orchestrator's lock
                continue

            if phase == "awaiting_confirmation":
                if result.winner == ip and not confirm_sent:
                    reply = stub.ConfirmAward(test_pb2.ConfirmRequest(
                        workload_id=workload_id, address=ip, accept=True))
                    print(f"[Client {ip}] ConfirmAward → {reply.status}: {reply.msg}")
                    confirm_sent = True
                time.sleep(0.5)
                continue

            # confirmed or unallocated: the allocation is final.
            return {
                "bid_price": total_price,
                "cpu_model": cpu_model,
                "location": location,
                "total_co2_g": total_co2_g,
                "server_response": response.contents,
                "ip": ip,
                "information": (f"{ip} will run the workload"
                                if result.winner == ip else
                                f"{ip} will not run the workload"),
                "auction_result": {
                    "winner": result.winner,
                    "bid_price": result.bid_price,
                    "final_price": result.final_price,
                    "auction_mode": result.auction_mode,
                    "winner_total_co2_g": result.winner_total_co2_g,
                    "winner_score": result.winner_score,
                    "phase": result.phase,
                    "msg": result.msg,
                },
            }
