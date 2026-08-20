import os
from dotenv import load_dotenv
from openai import OpenAI
from bs4 import BeautifulSoup
from model_test import get_model_bundle
import torch
import numpy as np

def find_cpu_score(cpu):
    load_dotenv()
    # print(os.path.abspath(os.path.join(os.path.dirname(__file__), "../cpu")))
    # return
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    base_dir = os.path.abspath(os.path.dirname(__file__))
    html_file = os.path.join(base_dir, "cpu_list.html")
    prompt_file = os.path.join(base_dir, "cpu_score_prompt.txt")

    with open(html_file, "r", encoding="utf-8") as f:
        html_content = f.read()

    with open(prompt_file, "r", encoding="utf-8") as f:
        prompt = f.read()

    soup = BeautifulSoup(html_content, "html.parser")
    results = []
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if not cells:
            continue
        if len(cells) < 2:
            continue
        cpu_name = cells[0].get_text(strip=True)     # CPU name in first cell
        cpu_value = cells[1].get_text(strip=True)    # First number in second cell
        results.append(f"{cpu_name}: {cpu_value}")

    content = "\n".join(results)

    response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[
        {"role": "system", "content": "You are a helpful assistant that extracts CPU benchmark scores."},
        {"role": "user", "content": prompt + "\n" + cpu},
        {"role": "user", "content": content}  # send first chunk (avoid token limit)
    ],
    temperature=0
    )

    raw_score = response.choices[0].message.content.strip()
    clean_score = raw_score.replace(",", "").replace("*", "")  # remove commas and asterisks
    # print(f"Score for cpu {cpu} is {clean_score}")
    return int(clean_score)


# Reference tables live in reference_data.py — the single source both for bid
# construction here and for the orchestrator's Layer-2 validation oracle (T12/T17).
from reference_data import (
    find_kWH,
    PUE_MAP,
    DEFAULT_PUE,
    GRID_INTENSITY_GCO2_PER_KWH,
    DEFAULT_GRID_INTENSITY,
    CPU_EMBODIED_KGCO2,
    DEFAULT_EMBODIED_KGCO2,
    HARDWARE_LIFETIME_HOURS,
    HARDWARE_UTILIZATION,
)


def get_system_features(run_time=3600):
    """Return a dict of model-ready features from the local system."""
    
    features = {
        "cores_per_task": 1,
        "num_cores_req": 1,
        "num_gpus_req": 0,
        "num_nodes_req": 1,
        "mem_req": 1,
        "num_tasks": 1,  # assume one task per core
        "run_time": run_time,    # user-provided or default
        "shared": 0,
        "priority": 99175,       # pick from bundle["ohe_columns"]
        "partition": 1           # pick from bundle["ohe_columns"]
    }

    return features

def preprocess_input(job_features: dict, bundle: dict) -> torch.Tensor:
    """
    Converts a raw feature dict into a scaled + encoded tensor for the model.
    """

    numeric_cols = ["cores_per_task", "num_cores_req", "num_gpus_req",
                    "num_nodes_req", "mem_req", "num_tasks", "run_time"]
    categorical_cols = ["shared", "priority", "partition"]
    ohe_cols = bundle["ohe_columns"]

    # 1️⃣ Scale numeric features
    numeric_vals = []
    for col, mean, scale in zip(numeric_cols, bundle["numeric_means"], bundle["numeric_scales"]):
        val = float(job_features.get(col, 0))
        numeric_vals.append((val - mean) / scale)
    numeric_array = np.array(numeric_vals, dtype=np.float32)

    # 2️⃣ One-hot encode categorical features
    ohe_vector = np.zeros(len(ohe_cols), dtype=np.float32)
    for i, ohe_col in enumerate(ohe_cols):
        cat, val = ohe_col.split("_", 1)
        if str(job_features.get(cat)) == val:
            ohe_vector[i] = 1.0

    # 3️⃣ Combine numeric + categorical
    x = np.concatenate([numeric_array, ohe_vector])
    return torch.tensor(x, dtype=torch.float32).unsqueeze(0)

def predict_power(job_features: dict) -> float:
    model, bundle = get_model_bundle()
    x = preprocess_input(job_features, bundle)
    with torch.no_grad():
        pred_scaled = model(x).item()

    # Undo target scaling (back to Watts)
    pred_power = pred_scaled * bundle["target_scale"] + bundle["target_mean"]
    return pred_power / 1000



def find_price(cpu_model: str, client_cpu: str, client_time: str, location: str):
    """Estimate cost ($) and carbon emissions (gCO2eq) for running the workload.

    Returns a dict with every input and intermediate so the caller can persist
    the full breakdown for thesis analysis.
    """
    score_client = find_cpu_score(client_cpu)
    my_score = find_cpu_score(cpu_model)

    execution_time_s = float(client_time) * score_client / my_score
    execution_time_h = execution_time_s / 3600.0

    job_features = get_system_features(run_time=execution_time_s)
    power_kW = predict_power(job_features)

    pue = PUE_MAP.get(location, DEFAULT_PUE)
    grid_gco2_per_kwh = GRID_INTENSITY_GCO2_PER_KWH.get(location, DEFAULT_GRID_INTENSITY)
    electricity_price = find_kWH(location)
    embodied_kg = CPU_EMBODIED_KGCO2.get(cpu_model, DEFAULT_EMBODIED_KGCO2)

    it_energy_kwh = power_kW * execution_time_h
    facility_energy_kwh = it_energy_kwh * pue

    total_price = facility_energy_kwh * electricity_price

    operational_co2_g = facility_energy_kwh * grid_gco2_per_kwh
    embodied_co2_g = (
        embodied_kg * 1000.0
        / HARDWARE_LIFETIME_HOURS
        / HARDWARE_UTILIZATION
    ) * execution_time_h
    total_co2_g = operational_co2_g + embodied_co2_g

    return {
        "execution_time_s": execution_time_s,
        "predicted_power_kW": power_kW,
        "pue": pue,
        "electricity_price_per_kwh": electricity_price,
        "grid_intensity_gco2_per_kwh": grid_gco2_per_kwh,
        "embodied_kg_total": embodied_kg,
        "it_energy_kwh": it_energy_kwh,
        "facility_energy_kwh": facility_energy_kwh,
        "total_price": total_price,
        "operational_co2_g": operational_co2_g,
        "embodied_co2_g": embodied_co2_g,
        "total_co2_g": total_co2_g,
    }

# if __name__ == "__main__":
#     print(find_price("12th Gen Intel Core i7-12650H", "12th Gen Intel Core i7-12650H", 1000, "London", 2))


# if __name__ == "__main__":
#     find_cpu_score("12th Gen Intel Core i7-12650H")
#     find_cpu_score("12th Gen Intel Core i7-12650H")
#     find_cpu_score("12th Gen Intel Core i7-12650H")

#     find_cpu_score("AMD Turion II N550 Dual-Core")
#     find_cpu_score("AMD Turion II N550 Dual-Core")
#     find_cpu_score("AMD Turion II N550 Dual-Core")

#     find_cpu_score("Apple M2 Max 12 Core 3680 MHz")
#     find_cpu_score("Apple M2 Max 12 Core 3680 MHz")
#     find_cpu_score("Apple M2 Max 12 Core 3680 MHz")