from fastapi import FastAPI
import uvicorn
import anyio
import client  # <-- import the functions above
import startAuction_client
import thread_client
import verifyPayment
import waiting_client
import settlement_client

app = FastAPI()


@app.on_event("startup")
async def _raise_thread_limiter():
    # FastAPI runs sync routes on anyio's default thread limiter (40 tokens by
    # default). At 50+ concurrent bidders, the overflow gets queued past the
    # 90s auction window and bids are silently dropped. Raise the cap.
    anyio.to_thread.current_default_thread_limiter().total_tokens = 256


@app.get("/history/{workload_id}")
def get_history(workload_id : str):
    result = client.get_history(workload_id)
    return result

@app.get("/startAuction/{workload_id}")
def start_auction(workload_id : str, ip: str, cpu_name : str = "", time: str = "",
                  auction_mode: str = "price", max_waiting_time: float = 0.0,
                  deadline_s: float = 0.0, max_budget: float = 0.0,
                  w_time: float = 0.0, w_energy: float = 0.0,
                  w_co2: float = 0.0, w_price: float = 0.0):
    """auction_mode: price | co2 | time | energy | balanced | hybrid | weighted.
    Empty cpu_name/time triggers the no-reference-runtime fallback (history
    median, else rejection). max_waiting_time / deadline_s / max_budget <= 0
    disable those constraints. w_* is used only with auction_mode=weighted
    and must sum to 1."""
    result = startAuction_client.start_auction(
        workload_id, cpu_name, time, ip, auction_mode, max_waiting_time,
        deadline_s, max_budget, w_time, w_energy, w_co2, w_price)
    return result

@app.get("/waitingTime/{ip}")
def get_waiting_time(ip : str):
    """Estimated waiting time (s) until node `ip` finishes its current workload."""
    return waiting_client.get_waiting_time(ip)

@app.get("/waitingTimes")
def list_waiting_times():
    """All nodes currently tracked as executing a workload."""
    return waiting_client.list_waiting_times()

@app.get("/workloadComplete/{workload_id}")
def workload_complete(workload_id : str, ip : str):
    """Winner notifies its workload finished so the node is marked idle again."""
    return waiting_client.report_complete(ip, workload_id)

@app.get("/seedBusy/{ip}")
def seed_busy(ip : str, total_duration_s : float, completion_pct : float,
              workload_id : str = "seeded"):
    """Experiment helper: mark `ip` as completion_pct% through a workload of
    total_duration_s seconds."""
    return waiting_client.seed_busy(ip, workload_id, total_duration_s, completion_pct)

@app.get("/resetSchedule")
def reset_schedule():
    """Experiment helper: clear the whole waiting-time registry."""
    return waiting_client.reset_schedule()

@app.get("/workloadInformation/{workload_id}")
def getWorkloadInformation(workload_id : str):
    result = thread_client.returnClientInformation(workload_id)
    return result

@app.get("/submitBids/{workload_id}")
def submit_bids(
    workload_id: str, ip: str, cpu_model, location,
    total_price, kW_execution, execution_time,
    total_co2_g: float = 0.0,
    operational_co2_g: float = 0.0,
    embodied_co2_g: float = 0.0,
    pue: float = 0.0,
    grid_intensity_gco2_per_kwh: float = 0.0,
    it_energy_kwh: float = 0.0,
    facility_energy_kwh: float = 0.0,
    electricity_price_per_kwh: float = 0.0,
    embodied_kg_total: float = 0.0,
    image_cached: bool = False,
    image_size_bytes: int = 0,
):
    result = thread_client.submit(
        workload_id, ip, cpu_model, location,
        total_price, kW_execution, execution_time,
        total_co2_g=total_co2_g,
        operational_co2_g=operational_co2_g,
        embodied_co2_g=embodied_co2_g,
        pue=pue,
        grid_intensity_gco2_per_kwh=grid_intensity_gco2_per_kwh,
        it_energy_kwh=it_energy_kwh,
        facility_energy_kwh=facility_energy_kwh,
        electricity_price_per_kwh=electricity_price_per_kwh,
        embodied_kg_total=embodied_kg_total,
        image_cached=image_cached,
        image_size_bytes=image_size_bytes,
    )
    return result


@app.get("/submitExecutionReport/{workload_id}")
def submit_execution_report(
    workload_id: str, ip: str, exec_duration_s: float, exit_code: int,
    rapl_energy_kwh: float = None,
    marginal_energy_kwh: float = None,
    cpu_total_ns: int = 0,
    online_cpus: int = 0,
    image_cached: bool = False,
    image_size_bytes: int = 0,
    pull_duration_s: float = 0.0,
):
    """Winner submits its execution evidence; the orchestrator reconciles it
    against the winning bid and settles the escrow (T18). Omit
    rapl_energy_kwh entirely when no trusted energy counter was available —
    the settlement is then marked energy-unverified."""
    return settlement_client.submit_execution_report(
        workload_id, ip, exec_duration_s, exit_code,
        rapl_energy_kwh=rapl_energy_kwh,
        marginal_energy_kwh=marginal_energy_kwh,
        cpu_total_ns=cpu_total_ns,
        online_cpus=online_cpus,
        image_cached=image_cached,
        image_size_bytes=image_size_bytes,
        pull_duration_s=pull_duration_s,
    )


@app.get("/settlement/{workload_id}")
def get_settlement(workload_id: str):
    """Settlement state and payout breakdown for a workload."""
    return settlement_client.get_settlement(workload_id)

@app.get("/getBalances")
def checkWinner():
    result = ""
    for i in range(0, 52):
        result += verifyPayment.verify_payment(f"10.0.0.{i}")
    return result



if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=3000)
