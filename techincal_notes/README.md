# 📚 Technical Notes Directory: Thesis Appendix & Project History

Welcome to the technical notes directory for the **ECEDiTS (Edge-Cloud Elastic Distributed Transaction Scheduler)** project. This directory serves as a comprehensive, research-grade archive documenting the design decisions, chronological development phases, experimental iterations, and core physical insights that shape the system. 

It is structured specifically to assist in compiling the final diploma thesis and future research papers.

---

## 🗺️ 1. Technical Notes Directory Map

*   **[README.md](file:///home/nikosthedev/Desktop/ECEDiTS/techincal_notes/README.md)** (This file): The project history, chronological commit analysis, and core philosophical way of thinking.
*   **[bidding_and_orchestration.md](file:///home/nikosthedev/Desktop/ECEDiTS/techincal_notes/bidding_and_orchestration.md)**: Details of the Vickrey Auction model, off-chain low-latency gRPC bidding, and CSV-based high-speed logging.
*   **[gpu_scaling_evolution.md](file:///home/nikosthedev/Desktop/ECEDiTS/techincal_notes/gpu_scaling_evolution.md)**: Deep dive into the GPU execution scaling anomalies, Tensor Cores, VRAM bottlenecks, and model fine-tuning.
*   **[score_llm_extraction.md](file:///home/nikosthedev/Desktop/ECEDiTS/techincal_notes/score_llm_extraction.md)**: Documentation of the local LLM score finder agent (`hardware-extractor-tuned-ministral`) and search space pre-filtering.
*   **[telemetry_and_calibration.md](file:///home/nikosthedev/Desktop/ECEDiTS/techincal_notes/telemetry_and_calibration.md)**: The hardware telemetry monitor (`monitor.py`), RAPL permission configurations, and workload calibration (~120s steady-state profile).
*   **[workload_prediction_and_fine_tuning.md](file:///home/nikosthedev/Desktop/ECEDiTS/techincal_notes/workload_prediction_and_fine_tuning.md)**: Fine-tuning details of the static code analysis agent (`p-and-ram-tuned-ministral`) and the PyTorch Power Multi-Layer Perceptron (MLP) architecture.

---

## 🕒 2. Chronological History of Commit Evolutions

Analyzing the commit logs of the ECEDiTS repository reveals four primary developmental phases:

```mermaid
timeline
    title ECEDiTS Evolution Timeline
    Phase 1 : Telemetry & Calibration : Duration-based loops -> Fixed ~120s steady-state runs : RAPL and permission fixes
    Phase 2 : Decentralized Bidding : Vickrey auctions -> Off-chain gRPC dispatch : Transition to CSV logging
    Phase 3 : LLM & ML Predictors : Local LLM score finders with candidate filters : Unsloth QLoRA fine-tuning for p & RAM
    Phase 4 : Hardware-Aware Refinements : Fixed CPU core-scaling thread bug : Added Laptop GPU TDP thermal penalty
```

### Phase 1: Telemetry, Calibration, and Steady-State Profiles
*   **Key Commits**: `ce7aa81` (CUDA compatibility fallback), `30ab782` (Duration-based 2-minute loops), `dd2df69` (Heavy task calibration), `aabb451` (Max cores transition).
*   **Our Way of Thinking**: Modern processors use aggressive boost technologies (Intel Turbo Boost, NVIDIA GPU Boost) that artificially inflate performance for short periods before thermal limits kick in. In this phase, we realized that short execution loops yield incorrect telemetry. We pivoted to **~120-second steady-state workloads** to force the hardware into thermal equilibrium. We also resolved OS-level permissions (`fix_permissions.sh`) so that unprivileged containers could query Intel RAPL telemetry.

### Phase 2: Bidding Protocol & Low-Latency Orchestration
*   **Key Commits**: `f18fc63` (Fabric-py chaincode tracking), `README.md` (Bypassing blockchain).
*   **Our Way of Thinking**: While blockchains (Hyperledger Fabric) guarantee decentralization, their consensus round-trip times (RTT) are too high (500ms+) for real-time task allocation. We pivoted to off-chain, peer-to-peer bidding via gRPC, restricting the blockchain's role to final settlement. To reduce database lock contention and virtualization overheads on the edge, we replaced MongoDB/MySQL logs with high-performance, structured **CSV logging**.

### Phase 3: LLM & ML Prediction Pipeline
*   **Key Commits**: `cac72ee` (Ministral agent fine-tuning & simulator), `81eb0f7` (Fine-tuning dataset tracking).
*   **Our Way of Thinking**: Matching raw hardware strings to scores and predicting code parallelization ($p$) cannot be done via simple regex. We introduced local LLMs (`ministral-3:3b` and `qwen2.5:7b`) on Ollama. To overcome score hallucination, we implemented a **Top-10 database candidate filter** inside the prompt. We then utilized **Unsloth QLoRA** to fine-tune the Ministral model on code scripts, allowing it to output the parallel fraction $p$ and RAM limits statically.

### Phase 4: Hardware-Aware Scaling Tweaks (Latest Breakthrough)
*   **Key Commits**: *Current Branch* (Score scaling correction, laptop thermal penalties).
*   **Our Way of Thinking**: During validation, we found high prediction errors (50%+ MAPE). We traced this to two abstract assumptions that violated physical realities:
    1.  **CPU Thread-Scaling Bug**: The code multiplied PassMark scores (which are already multi-threaded) by `logical_threads / physical_cores`, which double-counted capacity. We fixed this by capping the thread fraction at $1.0$ against logical threads.
    2.  **GPU Laptop Power Cliffs**: An RTX 3050 Laptop GPU runs at 35W–80W TDP, while an RTX 5060 Ti Desktop runs at 160W–220W. Sustained core workloads like `gpu_matrix_mul` immediately force the laptop GPU into thermal/power throttling, making it run 4.77x slower (whereas generic Geekbench OpenCL only shows a 2.22x difference). We solved this by applying a **50% thermal/power throttling penalty** to laptop GPUs under sustained core-heavy stress.
    *   **Result**: Slashed the prediction error of `gpu_matrix_mul` from **87.2% to 11.7%** and CPU MAPEs to under **20%**.

---

## 🧠 3. Our Way of Thinking: Bending Abstractions to Physical Realities

A critical component of this research is the transition from **abstract computer science metrics** to **physical hardware realities**. As you write the thesis, emphasize this progression:

```
[Abstract Software Assumption]  ----->  [Physical Reality Bottleneck]  ----->  [Hardware-Aware Tweak]
Linear core scaling                     Logical vs. Physical cores              Logical thread capping (<= 1.0)
Generic benchmark scores                Laptop TDP and thermal ceilings        Sustained Core Throttling Penalty
```

1.  **The Limits of Generic Benchmarks**: Geekbench OpenCL and CPU PassMark are short, synthetic tests. Real bidding orchestrators must understand that sustained workloads (like deep learning matrix operations) expose thermal throttling ceilings and specialized compute bottlenecks (like Tensor Cores vs. general-purpose ALUs).
2.  **Model Purity vs. Domain Alignment**: When addressing prediction drift, we avoided adding complex, hardcoded regex rules inside the production routing files. Instead, we aligned the training datasets for the fine-tuned LLM, letting the neural net naturally learn which workloads (e.g. PyTorch) require higher parallelizable dampening factors.
3.  **Heterogeneous Scaling is Non-Linear**: Linear speedups are a mathematical fantasy. In real-world networks, scheduling must account for logical-to-physical thread mappings, bus widths, power throttling, and GIL constraints.
