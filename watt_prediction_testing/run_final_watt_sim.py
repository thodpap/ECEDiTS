import re
import os

with open('/home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/watt_prediction_simulator.py', 'r') as f:
    content = f.read()

# Instead of changing BASE_DIR, let's create OUT_DIR
content = content.replace("BASE_DIR = Path(__file__).resolve().parent", "BASE_DIR = Path(__file__).resolve().parent\nOUT_DIR = BASE_DIR / 'final_results_with_capping'\nOUT_DIR.mkdir(exist_ok=True)")

# Replace where BASE_DIR is used for saving files with OUT_DIR
content = content.replace('BASE_DIR / f"{bench}_exhaustive_predictions.png"', 'OUT_DIR / f"{bench}_exhaustive_predictions.png"')
content = content.replace('BASE_DIR / "prediction_report.md"', 'OUT_DIR / "prediction_report.md"')
content = content.replace('BASE_DIR / "prediction_results_comparison.csv"', 'OUT_DIR / "prediction_results_comparison.csv"')

# Add wmape function
wmape_func = """
def calculate_wmape(actuals, predicteds):
    actuals = np.array(actuals)
    predicteds = np.array(predicteds)
    return np.sum(np.abs(actuals - predicteds)) / np.sum(actuals) * 100
"""
content = content.replace("def calculate_mape", wmape_func + "\ndef calculate_mape")

# Update prediction capturing
old_pred_block = """            # --- Cap the prediction only by the Idle boundary (remove TDP cap) ---
            watts_pred_final = max(tgt_idle, watts_scaled)
            
            target_runs.append({
                "tgt_cpu": tgt_cpu,
                "tgt_gpu": tgt_gpu,
                "tgt_cores": tgt_cores,
                "tgt_score": tgt_score,
                "actual_watts": tgt_watts,
                "pred_mlp_w": watts_pred_final
            })"""

new_pred_block = """            # --- Uncapped (Idle only) ---
            watts_pred_uncapped = max(tgt_idle, watts_scaled)
            
            # --- Capped to TDP ---
            watts_pred_capped = min(tgt_tdp, max(tgt_idle, watts_scaled))
            
            target_runs.append({
                "tgt_cpu": tgt_cpu,
                "tgt_gpu": tgt_gpu,
                "tgt_cores": tgt_cores,
                "tgt_score": tgt_score,
                "actual_watts": tgt_watts,
                "pred_mlp_uncapped": watts_pred_uncapped,
                "pred_mlp_capped": watts_pred_capped
            })"""
content = content.replace(old_pred_block, new_pred_block)

# Update error metrics calculation
old_metrics = """        # Calculate error metrics
        actuals = [r["actual_watts"] for r in target_runs]
        preds_mlp = [r["pred_mlp_w"] for r in target_runs]
        mape_mlp = calculate_mape(actuals, preds_mlp)
        
        simulation_results.append({
            "benchmark_name": bench,
            "mape_mlp": mape_mlp,
            "runs": target_runs,
            "is_gpu": is_gpu
        })"""

new_metrics = """        # Calculate error metrics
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
        })"""
content = content.replace(old_metrics, new_metrics)

# Update plot logic to show 3 bars
old_plot = """        plt.figure(figsize=(10, 5))
        sorted_runs = sorted(target_runs, key=lambda x: x["pred_mlp_w"])
        
        tgt_labels = [
            get_short_label(r['tgt_cpu'], r['tgt_gpu'], r['tgt_cores'], is_gpu)
            for r in sorted_runs
        ]
        
        actual_watts = [r["actual_watts"] for r in sorted_runs]
        mlp_watts = [r["pred_mlp_w"] for r in sorted_runs]
        
        x = np.arange(len(tgt_labels))
        width = 0.35
        
        plt.bar(x - width/2, actual_watts, width, label='Measured Actual Power', color='teal')
        plt.bar(x + width/2, mlp_watts, width, label=f'System LGBM Prediction (MAPE: {mape_mlp:.1f}%)', color='royalblue')"""

new_plot = """        plt.figure(figsize=(12, 6))
        sorted_runs = sorted(target_runs, key=lambda x: x["pred_mlp_uncapped"])
        
        tgt_labels = [
            get_short_label(r['tgt_cpu'], r['tgt_gpu'], r['tgt_cores'], is_gpu)
            for r in sorted_runs
        ]
        
        actual_watts = [r["actual_watts"] for r in sorted_runs]
        uncapped_watts = [r["pred_mlp_uncapped"] for r in sorted_runs]
        capped_watts = [r["pred_mlp_capped"] for r in sorted_runs]
        
        x = np.arange(len(tgt_labels))
        width = 0.25
        
        plt.bar(x - width, actual_watts, width, label='Measured Actual Power', color='teal')
        plt.bar(x, uncapped_watts, width, label=f'Raw ML (Uncapped) MAPE: {mape_uncapped:.1f}%', color='salmon')
        plt.bar(x + width, capped_watts, width, label=f'System Output (Capped) MAPE: {mape_capped:.1f}%', color='royalblue')"""
content = content.replace(old_plot, new_plot)

# Update report tables
old_summary_header = """        f.write("| Workload Name | Target Type | Evaluated Hardware Targets | System LightGBM MAPE |\\n")
        f.write("| :--- | :---: | :---: | :---: |\\n")
        for res in simulation_results:
            tgt_type = "GPU" if res['is_gpu'] else "CPU"
            f.write(f"| `{res['benchmark_name']}` | {tgt_type} | {len(res['runs'])} | **{res['mape_mlp']:.1f}%** |\\n")"""

new_summary_header = """        f.write("| Workload Name | Target Type | Targets | Uncapped MAPE | Capped MAPE | Capped WMAPE |\\n")
        f.write("| :--- | :---: | :---: | :---: | :---: | :---: |\\n")
        for res in simulation_results:
            tgt_type = "GPU" if res['is_gpu'] else "CPU"
            f.write(f"| `{res['benchmark_name']}` | {tgt_type} | {len(res['runs'])} | {res['mape_uncapped']:.1f}% | **{res['mape_capped']:.1f}%** | **{res['wmape_capped']:.1f}%** |\\n")"""
content = content.replace(old_summary_header, new_summary_header)

old_findings = """            f.write(f"- **System LightGBM MAPE**: `{res['mape_mlp']:.1f}%`  \\n\\n")
            
            f.write("#### Hardware Targets Breakdown:\\n\\n")
            f.write("| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |\\n")
            f.write("| :--- | :---: | :---: |\\n")
            for run in res["runs"]:
                tgt_lbl = f"{get_short_label(run['tgt_cpu'], run['tgt_gpu'], run['tgt_cores'], res['is_gpu'])} ({run['tgt_score']:,.0f})"
                f.write(f"| {tgt_lbl} | {run['actual_watts']:.2f}W | {run['pred_mlp_w']:.2f}W |\\n")"""

new_findings = """            f.write(f"- **Raw ML Uncapped MAPE**: `{res['mape_uncapped']:.1f}%`  \\n")
            f.write(f"- **System Capped MAPE**: `{res['mape_capped']:.1f}%`  \\n")
            f.write(f"- **System Capped WMAPE**: `{res['wmape_capped']:.1f}%`  \\n\\n")
            
            f.write("#### Hardware Targets Breakdown:\\n\\n")
            f.write("| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |\\n")
            f.write("| :--- | :---: | :---: | :---: |\\n")
            for run in res["runs"]:
                tgt_lbl = f"{get_short_label(run['tgt_cpu'], run['tgt_gpu'], run['tgt_cores'], res['is_gpu'])} ({run['tgt_score']:,.0f})"
                f.write(f"| {tgt_lbl} | {run['actual_watts']:.2f}W | {run['pred_mlp_uncapped']:.2f}W | {run['pred_mlp_capped']:.2f}W |\\n")"""
content = content.replace(old_findings, new_findings)

# Update CSV records
old_csv_records = """            csv_records.append({
                "benchmark_name": res["benchmark_name"],
                "target_cpu": run["tgt_cpu"],
                "target_gpu": run["tgt_gpu"],
                "target_cores": run["tgt_cores"],
                "target_score": run["tgt_score"],
                "actual_watts": run["actual_watts"],
                "predicted_mlp_w": run["pred_mlp_w"]
            })"""

new_csv_records = """            csv_records.append({
                "benchmark_name": res["benchmark_name"],
                "target_cpu": run["tgt_cpu"],
                "target_gpu": run["tgt_gpu"],
                "target_cores": run["tgt_cores"],
                "target_score": run["tgt_score"],
                "actual_watts": run["actual_watts"],
                "pred_mlp_uncapped": run["pred_mlp_uncapped"],
                "pred_mlp_capped": run["pred_mlp_capped"]
            })"""
content = content.replace(old_csv_records, new_csv_records)

with open('/home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/watt_prediction_simulator_final.py', 'w') as f:
    f.write(content)
