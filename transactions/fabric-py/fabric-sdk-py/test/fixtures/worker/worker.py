import os
import json
import time
import socket
import threading

import requests
import psutil
import docker

from find_price import find_price


FASTAPI_URL = "http://host.docker.internal:3000"  # for Docker Desktop. On Linux use host IP.
WORKLOAD_ID = "workload123"
IMAGE_NAME = "pkrimitsas/knapsack-solver:latest"
RUN_RECORDS_FILE = "run_records.jsonl"
IDLE_BASELINE_SECONDS = 5
STATS_POLL_INTERVAL_S = 1.0

CPU_MAP = {
    "10.0.0.1": "Apple M2 Max 12 Core 3680 MHz",
    "10.0.0.2": "AMD Turion II N550 Dual-Core",
    "10.0.0.3": "12th Gen Intel Core i7-12650H",
}

LOCATION_MAP = {
    "10.0.0.1": "Paris",
    "10.0.0.2": "New York",
    "10.0.0.3": "Toronto",
}


# ──────────────────────────── RAPL energy counters ────────────────────────────
# Linux + Intel/AMD only. Requires /sys/class/powercap to be readable by the
# worker process. Inside Docker, mount: -v /sys/class/powercap:/sys/class/powercap:ro
# Returns {} if unavailable, so callers should treat None / {} as "no telemetry".

RAPL_BASE = "/sys/class/powercap"


def read_rapl_energy_uj():
    """Snapshot every RAPL domain. Returns {domain_key: energy_uj} or {}."""
    if not os.path.isdir(RAPL_BASE):
        return {}
    out = {}
    try:
        entries = os.listdir(RAPL_BASE)
    except OSError:
        return {}
    for entry in entries:
        if not entry.startswith("intel-rapl:") and not entry.startswith("amd-rapl:"):
            continue
        path = os.path.join(RAPL_BASE, entry)
        try:
            with open(os.path.join(path, "name")) as f:
                name = f.read().strip()
            with open(os.path.join(path, "energy_uj")) as f:
                uj = int(f.read().strip())
        except (OSError, ValueError):
            continue
        out[f"{entry}:{name}"] = uj
    return out


def rapl_delta_joules(start, end):
    """Sum positive deltas across matching domains. Skips wraps. None if empty."""
    if not start or not end:
        return None
    total_uj = 0
    matched = False
    for k, v_start in start.items():
        v_end = end.get(k)
        if v_end is None:
            continue
        delta = v_end - v_start
        if delta < 0:
            # counter wrap; skip rather than guess max range
            continue
        total_uj += delta
        matched = True
    return (total_uj / 1e6) if matched else None


# ──────────────────────────── Idle baseline ────────────────────────────

def measure_idle_power(seconds=IDLE_BASELINE_SECONDS):
    """Sample idle power for `seconds`. Returns (idle_power_W, idle_cpu_pct)."""
    psutil.cpu_percent(interval=None)
    rapl_a = read_rapl_energy_uj()
    t0 = time.time()
    time.sleep(seconds)
    elapsed = time.time() - t0
    rapl_b = read_rapl_energy_uj()
    cpu_pct = psutil.cpu_percent(interval=None)
    energy_J = rapl_delta_joules(rapl_a, rapl_b)
    power_W = (energy_J / elapsed) if (energy_J is not None and elapsed > 0) else None
    return power_W, cpu_pct


# ──────────────────────────── Image pull tracking ────────────────────────────

def pull_image_tracked(client, image_name):
    """Pull image and return (image, bytes_downloaded, image_size_bytes).

    bytes_downloaded counts compressed bytes actually pulled (0 if cached).
    image_size_bytes is the on-disk uncompressed size.
    """
    api = client.api
    bytes_per_layer = {}
    for chunk in api.pull(image_name, stream=True, decode=True):
        layer = chunk.get("id")
        prog = chunk.get("progressDetail") or {}
        cur = prog.get("current")
        if layer and cur is not None:
            # max-per-layer to handle retry/reset of the progress counter
            bytes_per_layer[layer] = max(bytes_per_layer.get(layer, 0), cur)
    image = client.images.get(image_name)
    return image, sum(bytes_per_layer.values()), image.attrs.get("Size", 0)


# ──────────────────────────── Container stats polling ────────────────────────────

def _read_cpu_freq_mhz():
    f = psutil.cpu_freq()
    return f.current if f else None


def poll_container_stats(container, samples, stop_event, interval=STATS_POLL_INTERVAL_S):
    """Poll docker stats for the workload container; append (ts, stats, host) tuples.

    Also captures host CPU frequency and host CPU% per sample so DVFS effects
    and host contention are visible in the record.
    """
    psutil.cpu_percent(interval=None)  # prime the percent baseline
    while not stop_event.is_set():
        try:
            s = container.stats(stream=False)
        except Exception:
            break
        host = {
            "cpu_freq_mhz": _read_cpu_freq_mhz(),
            "cpu_pct_host": psutil.cpu_percent(interval=None),
        }
        ts = time.time()
        samples.append((ts, s, host))
        # Live one-line summary (parity with the old monitor_resources output).
        try:
            cpu_total_ns = s["cpu_stats"]["cpu_usage"]["total_usage"]
            mem_use = s["memory_stats"].get("usage", 0)
            online = s["cpu_stats"].get("online_cpus") or 1
            print(
                f"[stats] cpu_ns={cpu_total_ns} mem={mem_use/1e6:.1f}MB "
                f"online_cpus={online} host_cpu={host['cpu_pct_host']:.1f}% "
                f"freq={host['cpu_freq_mhz']}MHz",
                flush=True,
            )
        except (KeyError, TypeError):
            pass
        if stop_event.wait(interval):
            break


def summarize_container_stats(samples):
    """Reduce raw stats samples to a summary dict."""
    if not samples:
        return {"samples": 0}

    first_ts, first, _ = samples[0]
    last_ts, last, _ = samples[-1]

    def _g(d, *keys, default=0):
        cur = d
        for k in keys:
            if not isinstance(cur, dict):
                return default
            cur = cur.get(k)
            if cur is None:
                return default
        return cur

    cpu_total_ns = _g(last, "cpu_stats", "cpu_usage", "total_usage") - _g(
        first, "cpu_stats", "cpu_usage", "total_usage"
    )
    duration_s = max(last_ts - first_ts, 1e-6)
    online_cpus = _g(last, "cpu_stats", "online_cpus") or len(
        _g(last, "cpu_stats", "cpu_usage", "percpu_usage", default=[]) or []
    ) or 1
    cpu_pct_avg_per_core = (cpu_total_ns / 1e9) / duration_s / online_cpus * 100.0

    mem_usages = [_g(s, "memory_stats", "usage") for _, s, _ in samples]
    mem_peak = max(mem_usages) if mem_usages else 0
    mem_avg = (sum(mem_usages) / len(mem_usages)) if mem_usages else 0

    blkio_read = blkio_write = 0
    for entry in _g(last, "blkio_stats", "io_service_bytes_recursive") or []:
        op = (entry.get("op") or "").lower()
        val = entry.get("value", 0)
        if op == "read":
            blkio_read += val
        elif op == "write":
            blkio_write += val

    net_rx = net_tx = 0
    for _, stats in (_g(last, "networks") or {}).items():
        net_rx += stats.get("rx_bytes", 0)
        net_tx += stats.get("tx_bytes", 0)

    freqs = [h.get("cpu_freq_mhz") for _, _, h in samples if h.get("cpu_freq_mhz") is not None]
    host_cpu = [h.get("cpu_pct_host") for _, _, h in samples if h.get("cpu_pct_host") is not None]

    return {
        "samples": len(samples),
        "duration_s": duration_s,
        "cpu_total_ns": cpu_total_ns,
        "cpu_pct_avg_per_core": cpu_pct_avg_per_core,
        "online_cpus": online_cpus,
        "mem_peak_bytes": mem_peak,
        "mem_avg_bytes": mem_avg,
        "blkio_read_bytes": blkio_read,
        "blkio_write_bytes": blkio_write,
        "net_rx_bytes": net_rx,
        "net_tx_bytes": net_tx,
        "host_cpu_freq_mhz_min": min(freqs) if freqs else None,
        "host_cpu_freq_mhz_avg": (sum(freqs) / len(freqs)) if freqs else None,
        "host_cpu_freq_mhz_max": max(freqs) if freqs else None,
        "host_cpu_pct_avg": (sum(host_cpu) / len(host_cpu)) if host_cpu else None,
    }


# ──────────────────────────── Persistence ────────────────────────────

def persist_run_record(record, path=RUN_RECORDS_FILE):
    base = os.path.dirname(os.path.abspath(__file__))
    full = os.path.join(base, path)
    with open(full, "a") as f:
        f.write(json.dumps(record, default=str) + "\n")


# ──────────────────────────── Image cache check (T14) ────────────────────────────

def check_image_cached(image_name=IMAGE_NAME):
    """(cached, size_bytes) for the workload image at BID time, so the
    orchestrator can price the transfer term into completion time. size is 0
    when unknown (image absent and no local metadata)."""
    try:
        client = docker.from_env()
        image = client.images.get(image_name)
        return True, image.attrs.get("Size", 0)
    except Exception:
        return False, 0


# ──────────────────────────── Workload orchestration ────────────────────────────

def run_workload(estimate, cpu_model, location):
    host = socket.gethostname()

    print(f"[{host}] measuring idle baseline ({IDLE_BASELINE_SECONDS}s)...", flush=True)
    idle_power_W, idle_cpu_pct = measure_idle_power()
    print(f"  idle: power={idle_power_W} W, cpu={idle_cpu_pct:.1f}%", flush=True)

    cpu_freq_start_mhz = _read_cpu_freq_mhz()

    client = docker.from_env()

    print(f"[{host}] pulling {IMAGE_NAME}...", flush=True)
    pull_t0 = time.time()
    image, pull_bytes, image_size = pull_image_tracked(client, IMAGE_NAME)
    pull_duration = time.time() - pull_t0
    print(
        f"  pulled: downloaded={pull_bytes/1e6:.2f} MB, image_size={image_size/1e6:.2f} MB, "
        f"duration={pull_duration:.2f}s",
        flush=True,
    )

    rapl_start = read_rapl_energy_uj()
    exec_start = time.time()

    container = client.containers.run(IMAGE_NAME, detach=True, remove=False)

    samples = []
    stop_evt = threading.Event()
    stats_thread = threading.Thread(
        target=poll_container_stats,
        args=(container, samples, stop_evt, STATS_POLL_INTERVAL_S),
        daemon=True,
    )
    stats_thread.start()

    exit_code = None
    try:
        for line in container.logs(stream=True):
            print(line.decode().strip(), flush=True)
        result = container.wait()
        exit_code = result.get("StatusCode")
    finally:
        stop_evt.set()
        stats_thread.join(timeout=3)
        try:
            container.remove(force=True)
        except Exception:
            pass

    exec_duration = time.time() - exec_start
    rapl_end = read_rapl_energy_uj()
    rapl_energy_J = rapl_delta_joules(rapl_start, rapl_end)
    rapl_energy_kwh = (rapl_energy_J / 3.6e6) if rapl_energy_J is not None else None

    # Marginal energy = total observed minus what would have been drawn idle.
    marginal_energy_kwh = None
    if rapl_energy_kwh is not None and idle_power_W is not None:
        idle_kwh = (idle_power_W * exec_duration) / 3.6e6
        marginal_energy_kwh = max(rapl_energy_kwh - idle_kwh, 0.0)

    cpu_freq_end_mhz = _read_cpu_freq_mhz()
    container_summary = summarize_container_stats(samples)

    record = {
        "ts_utc": time.time(),
        "host": host,
        "cpu_model": cpu_model,
        "location": location,
        "image": IMAGE_NAME,
        "image_pull": {
            "bytes_downloaded": pull_bytes,
            "image_size_bytes": image_size,
            "duration_s": pull_duration,
        },
        "exec_start_ts": exec_start,
        "exec_duration_s": exec_duration,
        "exit_code": exit_code,
        "idle_power_W": idle_power_W,
        "idle_cpu_pct": idle_cpu_pct,
        "cpu_freq_start_mhz": cpu_freq_start_mhz,
        "cpu_freq_end_mhz": cpu_freq_end_mhz,
        "rapl_energy_J": rapl_energy_J,
        "rapl_energy_kwh": rapl_energy_kwh,
        "marginal_energy_kwh": marginal_energy_kwh,
        "container": container_summary,
        "estimate": estimate,
    }

    persist_run_record(record)
    print("─── run record ───", flush=True)
    print(json.dumps(record, indent=2, default=str), flush=True)
    print(f"workload finished in {exec_duration:.2f}s (exit={exit_code})", flush=True)
    return record


def submit_execution_report(ip, record):
    """Send the winner's execution evidence to the orchestrator (T18).

    The settlement reconciles it against the bid: energy-based when RAPL was
    readable, time-based (energy-unverified) otherwise — the None fields are
    omitted so the orchestrator sees energy_available=False rather than a
    fabricated zero.
    """
    container = record.get("container") or {}
    params = {
        "ip": ip,
        "exec_duration_s": record["exec_duration_s"],
        "exit_code": record["exit_code"] if record["exit_code"] is not None else 1,
        "cpu_total_ns": container.get("cpu_total_ns") or 0,
        "online_cpus": container.get("online_cpus") or 0,
        "image_cached": record["image_pull"]["bytes_downloaded"] == 0,
        "image_size_bytes": record["image_pull"]["image_size_bytes"],
        "pull_duration_s": record["image_pull"]["duration_s"],
    }
    if record.get("rapl_energy_kwh") is not None:
        params["rapl_energy_kwh"] = record["rapl_energy_kwh"]
    if record.get("marginal_energy_kwh") is not None:
        params["marginal_energy_kwh"] = record["marginal_energy_kwh"]
    resp = requests.get(
        f"{FASTAPI_URL}/submitExecutionReport/{WORKLOAD_ID}",
        params=params, timeout=60,
    ).json()
    print(f"[{ip}] settlement: {json.dumps(resp, indent=2)}", flush=True)
    return resp


def main():
    ip = socket.gethostname()
    cpu_model = CPU_MAP.get(ip, "Unknown-CPU")
    location = LOCATION_MAP.get(ip, "Unknown-Location")

    resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{WORKLOAD_ID}").json()
    client_cpu_model = resp["client_cpu"]
    client_time = resp["client_time"]

    estimate = find_price(cpu_model, client_cpu_model, client_time, location)
    image_cached, image_size = check_image_cached()

    bid_params = {
        "ip": ip,
        "cpu_model": cpu_model,
        "location": location,
        "total_price": estimate["total_price"],
        "kW_execution": estimate["predicted_power_kW"],
        "execution_time": estimate["execution_time_s"],
        "total_co2_g": estimate["total_co2_g"],
        "operational_co2_g": estimate["operational_co2_g"],
        "embodied_co2_g": estimate["embodied_co2_g"],
        "pue": estimate["pue"],
        "grid_intensity_gco2_per_kwh": estimate["grid_intensity_gco2_per_kwh"],
        "it_energy_kwh": estimate["it_energy_kwh"],
        "facility_energy_kwh": estimate["facility_energy_kwh"],
        "electricity_price_per_kwh": estimate["electricity_price_per_kwh"],
        "embodied_kg_total": estimate["embodied_kg_total"],
        "image_cached": image_cached,
        "image_size_bytes": image_size,
    }
    resp = requests.get(
        f"{FASTAPI_URL}/submitBids/{WORKLOAD_ID}", params=bid_params
    ).json()

    if resp["auction_result"]["winner"] == ip and \
            resp["auction_result"].get("phase", "confirmed") == "confirmed":
        print(f"[{ip}] won bid (confirmed); running workload...", flush=True)
        record = run_workload(estimate, cpu_model, location)

        # Execution evidence -> reconciliation -> settlement (T18). This also
        # frees the node in the orchestrator's waiting-time registry.
        try:
            submit_execution_report(ip, record)
        except Exception as e:
            print(f"[{ip}] could not submit execution report ({e}); "
                  f"the orchestrator will settle it as non-delivery at the "
                  f"report deadline", flush=True)

        # Legacy best-effort completion notice: harmless after settlement
        # (the registry entry is already cleared), kept for compatibility.
        try:
            done = requests.get(
                f"{FASTAPI_URL}/workloadComplete/{WORKLOAD_ID}",
                params={"ip": ip},
                timeout=30,
            )
            print(f"[{ip}] completion reported: {done.text}", flush=True)
        except Exception as e:
            print(f"[{ip}] could not report completion ({e}); "
                  f"orchestrator will expire the estimate on its own", flush=True)


if __name__ == "__main__":
    main()
