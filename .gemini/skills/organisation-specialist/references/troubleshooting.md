# ECEDiTS Troubleshooting Guide

Common issues and diagnostic steps for the ECEDiTS system.

## 1. Local Orchestrator not bidding
- **Check Registration**: Ensure the local orchestrator has successfully registered with the Global Orchestrator. Check `global_telemetry` or `registered_clusters` in `auctionDB`.
- **Verify Trigger**: Check logs for "Received bidding trigger". If not received, the Global Orchestrator might be unable to reach the Local Orchestrator's HTTP port (default 8000).
- **Check Worker Status**: Ensure at least one worker is reporting a "free" status.
- **Blockchain Connectivity**: If `fabric_ready` is False, the local orchestrator might time out trying to connect to the peer. Check `test/fixtures/network.json`.

## 2. 'find_price' taking too long
- **Ollama Status**: The `find_price` script relies on `ollama`. If it's the first time running, it might be pulling a model (`ministral-3:3b`). 
- **LLM Parsing Errors**: Check logs for "Could not parse JSON score". This happens if the LLM output is not in the expected format.
- **Resource Exhaustion**: Running an LLM (even a small one) on a worker already executing a workload can cause significant slowdowns.

## 3. Global Orchestrator timeouts
- **Auction Duration**: If `AUCTION_DURATION_SECONDS` is too low, it might close before all bids arrive.
- **Bid Rejection**: Bids might be rejected if the `workload_id` doesn't match or the `workload_type` (CPU/GPU) is incorrect.

## 4. Blockchain Errors
- **Channel Creation**: If the channel `businesschannel` wasn't created, transactions will fail.
- **Chaincode Version**: Ensure the chaincode `example_cc` is installed and instantiated/upgraded on all peers.
- **Wait for Event**: The `wait_for_event=True` flag in chaincode calls can cause hangs if the event hub is not working correctly.

## 5. Worker Issues
- **Docker Access**: The worker needs access to the Docker daemon and permissions to run containers with `--device=gpu` (for GPU workers).
- **Metric Collection**: If `nvidia-smi` is not available, GPU telemetry will fail.
- **Container Pulling**: If the `WORKLOAD_IMAGE` is not present locally, pulling it during an auction can exceed the deadline.

## 6. Docker Build Pip Timeouts
- **Symptoms**: `ReadTimeoutError` during `pip install` when downloading large packages like `torch` or `nvidia-cudnn`.
- **Fix**: Use the `--default-timeout=1000` flag in the `pip install` command within the `Dockerfile`.
- **Example**: `RUN pip install --no-cache-dir --default-timeout=1000 -r requirements.txt`
