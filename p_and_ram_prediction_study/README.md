# Workload Parallelism (p) and Peak RAM Prediction Study

This directory serves as the research and design hub for the ECEDiTS project's workload analysis subsystem. It documents the implementation of the `qwen2.5:7b`-powered agent that predicts parallelisable fraction `p` (for Amdahl's Law dampening) and estimates peak memory (RAM) requirements.

## Objectives
1.  **Eliminate User Input Errors**: Prior to this study, the client frontend required manual entry of target workload memory limits (e.g., `Memory Req (MB)`), leading to operator overhead, guesses, or system configuration mismatches.
2.  **Centralize Predictions (Orchestrator Migration)**: Move LLM inference from local cluster nodes to the **Global Orchestrator**. This ensures:
    -   **Single Run Efficiency**: The resource-heavy 7B parameter model runs exactly *once* per auction, rather than running concurrently across 10+ bidding nodes.
    -   **Consistency**: All nodes bid based on the exact same predicted parameters (`p` and `RAM`).
    -   **Reduced Cluster Overhead**: Local worker nodes do not need to host/run Ollama `qwen2.5:7b`, freeing up memory and compute for actual workload execution.

## Methodology & Architecture

### 1. Unified Qwen 2.5 7B Prediction Prompt
We feed the raw Python script source code of the benchmark workload to `qwen2.5:7b` via local Ollama. The agent acts as an expert system performance engineer, returning a single structured JSON response containing:
-   `p_value`: The Amdahl's Law parallelisable fraction (float between 0.0 and 1.0).
-   `ram_usage_mb`: The predicted peak memory consumption in Megabytes (MB).
-   `reasoning`: Detailed code-level justification explaining the prediction (e.g., checking imports like `multiprocessing`, `joblib`, memory allocations like large NumPy arrays, or network/IO bottlenecks).

### 2. Global Orchestrator Propagation
-   **Execution**: When `StartAuction` is called on the global orchestrator (`server.py`), the orchestrator reads the workload script and runs the LLM prediction.
-   **Storage**: The estimated RAM is stored as `self.client_memory` (overwriting the client-submitted memory request), and the predicted `p` is stored as `self.client_p_value`.
-   **gRPC Protocol Propagation**: To maintain strict backwards compatibility with protobuf specifications without rebuilding/breaking existing clients, the orchestrator serializes `p_value` into the `time` field using a pipe delimiter: `"{estimated_time}|{p_value}"` (e.g. `"300|0.85"`).
-   **Deserialization**:
    -   `thread_client.py` and `api.py` split the `time` field to extract both `client_time` and `p_value`.
    -   The `/workloadInformation` REST endpoint returns both values as separate JSON keys.
    -   Bidding cluster nodes fetch this REST response, extract the pre-calculated `p_value`, and bypass their local `predict_p_value` calculation entirely.

## Directory Layout

### [implementation/](./implementation/)
Contains the core prediction module.
-   [predict_agent.py](./implementation/predict_agent.py): The main agent runner that loads workload script files, connects to the local Ollama runtime, queries the model, and parses the structured JSON results.
