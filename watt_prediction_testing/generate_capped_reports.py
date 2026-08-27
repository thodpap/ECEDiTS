import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

BASE_DIR = Path('/home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing')
CSV_IN = BASE_DIR / "prediction_results_comparison.csv"
OUT_DIR = BASE_DIR / "final_results_with_capping"
OUT_DIR.mkdir(exist_ok=True)

df = pd.read_csv(CSV_IN)

# Setup specs
cpu_tdps = {'7900X': 170.0, '12450H': 45.0, '12650H': 45.0, 'default': 65.0}
gpu_tdps = {'5060': 190.0, '3050': 68.0, '4070': 200.0, 'default': 100.0}

def get_tdp(target_str, tdps_dict, default_val):
    target_str = str(target_str).upper()
    for k, v in tdps_dict.items():
        if k in target_str:
            return v
    return default_val

def calculate_mape(actuals, predicteds):
    actuals = np.array(actuals)
    predicteds = np.array(predicteds)
    actuals = np.where(actuals == 0, 1e-5, actuals)
    return np.mean(np.abs((actuals - predicteds) / actuals)) * 100

def calculate_wmape(actuals, predicteds):
    actuals = np.array(actuals)
    predicteds = np.array(predicteds)
    return np.sum(np.abs(actuals - predicteds)) / np.sum(actuals) * 100

def get_short_label(cpu, gpu, cores, is_gpu):
    if is_gpu and pd.notna(gpu) and gpu != "NaN" and gpu != "None":
        return f"{gpu} (C={cores})"
    else:
        return f"{cpu} (C={cores})"

simulation_results = []
benchmarks = df['benchmark_name'].unique()

sns.set_theme(style="darkgrid")

for bench in benchmarks:
    bench_df = df[df['benchmark_name'] == bench]
    target_runs = []
    is_gpu = bench.startswith("gpu_")
    
    for _, row in bench_df.iterrows():
        tgt_cpu = row['target_cpu']
        tgt_gpu = row['target_gpu']
        tgt_cores = row['target_cores']
        tgt_score = row['target_score']
        actual_watts = float(row['actual_watts'])
        pred_w = float(row['predicted_mlp_w']) # this is currently uncapped
        
        # Calculate TDP
        if is_gpu and pd.notna(tgt_gpu) and str(tgt_gpu) not in ['nan', 'None']:
            tdp = get_tdp(tgt_gpu, gpu_tdps, 100.0)
        else:
            tdp = get_tdp(tgt_cpu, cpu_tdps, 65.0)
            
        watts_pred_uncapped = pred_w
        watts_pred_capped = min(tdp, pred_w)
        
        target_runs.append({
            "tgt_cpu": tgt_cpu,
            "tgt_gpu": tgt_gpu,
            "tgt_cores": tgt_cores,
            "tgt_score": tgt_score,
            "actual_watts": actual_watts,
            "pred_mlp_uncapped": watts_pred_uncapped,
            "pred_mlp_capped": watts_pred_capped
        })
        
    actuals = [r["actual_watts"] for r in target_runs]
    preds_uncapped = [r["pred_mlp_uncapped"] for r in target_runs]
    preds_capped = [r["pred_mlp_capped"] for r in target_runs]
    
    mape_uncapped = calculate_mape(actuals, preds_uncapped)
    wmape_uncapped = calculate_wmape(actuals, preds_uncapped)
    mape_capped = calculate_mape(actuals, preds_capped)
    wmape_capped = calculate_wmape(actuals, preds_capped)
    
    simulation_results.append({
        "benchmark_name": bench,
        "mape_uncapped": mape_uncapped,
        "wmape_uncapped": wmape_uncapped,
        "mape_capped": mape_capped,
        "wmape_capped": wmape_capped,
        "runs": target_runs,
        "is_gpu": is_gpu
    })
    
    # Plotting
    plt.figure(figsize=(12, 6))
    sorted_runs = sorted(target_runs, key=lambda x: x["pred_mlp_uncapped"])
    
    tgt_labels = [get_short_label(r['tgt_cpu'], r['tgt_gpu'], r['tgt_cores'], is_gpu) for r in sorted_runs]
    
    actual_watts = [r["actual_watts"] for r in sorted_runs]
    uncapped_watts = [r["pred_mlp_uncapped"] for r in sorted_runs]
    capped_watts = [r["pred_mlp_capped"] for r in sorted_runs]
    
    x = np.arange(len(tgt_labels))
    width = 0.25
    
    plt.bar(x - width, actual_watts, width, label='Measured Actual Power', color='teal')
    plt.bar(x, uncapped_watts, width, label=f'Raw ML (Uncapped) MAPE: {mape_uncapped:.1f}%', color='salmon')
    plt.bar(x + width, capped_watts, width, label=f'System Output (Capped) MAPE: {mape_capped:.1f}%', color='royalblue')
    
    plt.ylabel('Average Power (Watts)', fontsize=12)
    plt.title(f'System LGBM Power Prediction Validation: {bench}', fontsize=12, fontweight='bold')
    plt.xticks(x, tgt_labels, rotation=30, ha='right', fontsize=9)
    plt.legend(fontsize=10)
    plt.tight_layout()
    
    plot_path = OUT_DIR / f"{bench}_exhaustive_predictions.png"
    plt.savefig(plot_path)
    plt.close()
    
# Generate Report
report_path = OUT_DIR / "prediction_report.md"
with open(report_path, "w", encoding="utf-8") as f:
    f.write("# 📈 Performance Power Prediction Simulation Report (Final With Capping)\n\n")
    f.write("This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent**. It explicitly compares the Raw ML predictions (which suffer from Datacenter scale skewness) vs the Final System output (which is bounded by the target node TDP capacities).\n\n")
    
    f.write("## Summary Statistics Table\n\n")
    f.write("| Workload Name | Target Type | Targets | Uncapped MAPE | Capped MAPE | Capped WMAPE |\n")
    f.write("| :--- | :---: | :---: | :---: | :---: | :---: |\n")
    
    total_mape_uncapped = []
    total_mape_capped = []
    total_wmape_capped = []
    
    for res in simulation_results:
        tgt_type = "GPU" if res['is_gpu'] else "CPU"
        f.write(f"| `{res['benchmark_name']}` | {tgt_type} | {len(res['runs'])} | {res['mape_uncapped']:.1f}% | **{res['mape_capped']:.1f}%** | **{res['wmape_capped']:.1f}%** |\n")
        total_mape_uncapped.append(res['mape_uncapped'])
        total_mape_capped.append(res['mape_capped'])
        total_wmape_capped.append(res['wmape_capped'])
        
    f.write(f"| **AVERAGE** | - | - | **{np.mean(total_mape_uncapped):.1f}%** | **{np.mean(total_mape_capped):.1f}%** | **{np.mean(total_wmape_capped):.1f}%** |\n\n")

    f.write("\n## Analytical Findings\n\n")
    for res in simulation_results:
        tgt_type = "GPU" if res['is_gpu'] else "CPU"
        f.write(f"### 🎯 Case Study: `{res['benchmark_name']}` ({tgt_type} Workload)\n\n")
        f.write(f"- **Raw ML Uncapped MAPE**: `{res['mape_uncapped']:.1f}%`  \n")
        f.write(f"- **System Capped MAPE**: `{res['mape_capped']:.1f}%`  \n")
        f.write(f"- **System Capped WMAPE**: `{res['wmape_capped']:.1f}%`  \n\n")
        
        f.write("#### Hardware Targets Breakdown:\n\n")
        f.write("| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |\n")
        f.write("| :--- | :---: | :---: | :---: |\n")
        for run in res["runs"]:
            tgt_lbl = f"{get_short_label(run['tgt_cpu'], run['tgt_gpu'], run['tgt_cores'], res['is_gpu'])} ({run['tgt_score']:,.0f})"
            f.write(f"| {tgt_lbl} | {run['actual_watts']:.2f}W | {run['pred_mlp_uncapped']:.2f}W | **{run['pred_mlp_capped']:.2f}W** |\n")
        
        f.write(f"\n![System LGBM scaling curve chart for {res['benchmark_name']}]({res['benchmark_name']}_exhaustive_predictions.png)\n\n")
        f.write("---\n\n")

# Save updated CSV
csv_out_path = OUT_DIR / "prediction_results_comparison_final.csv"
csv_records = []
for res in simulation_results:
    for run in res["runs"]:
        csv_records.append({
            "benchmark_name": res["benchmark_name"],
            "target_cpu": run["tgt_cpu"],
            "target_gpu": run["tgt_gpu"],
            "target_cores": run["tgt_cores"],
            "target_score": run["tgt_score"],
            "actual_watts": run["actual_watts"],
            "pred_mlp_uncapped": run["pred_mlp_uncapped"],
            "pred_mlp_capped": run["pred_mlp_capped"]
        })
pd.DataFrame(csv_records).to_csv(csv_out_path, index=False)

print(f"📊 Processed everything successfully! Results saved in {OUT_DIR}")
