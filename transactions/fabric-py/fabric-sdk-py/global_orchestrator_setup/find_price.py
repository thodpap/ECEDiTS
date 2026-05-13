import os
from dotenv import load_dotenv
from openai import OpenAI
from bs4 import BeautifulSoup
from model_test import get_model_bundle
import torch
import numpy as np

def find_cpu_score(cpu):
    load_dotenv("../../../.env")
    # print(os.path.abspath(os.path.join(os.path.dirname(__file__), "../cpu")))
    # return
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../cpu"))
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


def find_kWH(location: str):
    electricity_prices = {
        "New York": 0.21,
        "Berlin": 0.35,
        "Tokyo": 0.28,
        "Mumbai": 0.10,
        "São Paulo": 0.15,
        "London": 0.30,
        "Sydney": 0.25,
        "Toronto": 0.18,
        "Cape Town,": 0.14,
        "Paris": 0.32,
    }
    return electricity_prices.get(location, 0.20)


def get_system_features(num_cores, run_time=3600):
    """Return a dict of model-ready features from the local system."""
    # Match the NUMERIC_COLS from training exactly:
    # ["num_cores_req", "num_gpus_req", "num_nodes_req", "mem_req", "num_tasks", "run_time"]
    features = {
        "num_cores_req": num_cores,
        "num_gpus_req": 0,
        "num_nodes_req": 1,
        "mem_req": 1.0, # Default 1GB
        "num_tasks": num_cores,
        "run_time": run_time,
        "shared": 0,
        "priority": 99175,
        "partition": 1
    }

    return features

def preprocess_input(job_features: dict, bundle: dict) -> torch.Tensor:
    """
    Converts a raw feature dict into a scaled + encoded tensor for the model.
    """
    # IMPORTANT: This list must match the order and content of NUMERIC_COLS in training
    numeric_cols = ["num_cores_req", "num_gpus_req", "num_nodes_req", "mem_req", "num_tasks", "run_time"]
    ohe_cols = bundle["ohe_columns"]

    # 1️⃣ Scale numeric features
    numeric_vals = []
    for col, mean, scale in zip(numeric_cols, bundle["numeric_means"], bundle["numeric_scales"]):
        val = float(job_features.get(col, 0))
        norm_val = (val - mean) / scale
        numeric_vals.append(norm_val)
        print(f"DEBUG: Feature {col}: raw={val}, mean={mean}, scale={scale} -> normalized={norm_val:.4f}")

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
    print(f"DEBUG: MLP Prediction (raw scaled)={pred_scaled:.4f} -> {pred_power:.2f} Watts")
    return pred_power / 1000



def find_price(cpu_model : str, client_cpu: str, client_time: str, location: str, num_cores):
    print(f"DEBUG: Resolving score for client: {client_cpu}")
    score_client = find_cpu_score(client_cpu)
    print(f"DEBUG: Client score: {score_client}")
    
    print(f"DEBUG: Resolving score for self: {cpu_model}")
    my_score = find_cpu_score(cpu_model)
    print(f"DEBUG: My score: {my_score}")
    
    if my_score == 0:
        my_score = 1.0

    execution_time = float(client_time) * score_client / my_score
    job_features = get_system_features(num_cores)
    
    try:
        kW_prediction = predict_power(job_features)
    except Exception as e:
        print(f"ERROR: ML Power prediction failed: {e}")
        kW_prediction = 1.0 # fallback

    total_price = execution_time * find_kWH(location) * kW_prediction
    return total_price, kW_prediction, execution_time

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