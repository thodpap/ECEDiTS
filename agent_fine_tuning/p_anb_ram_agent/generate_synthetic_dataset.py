import os
import json
import time
import google.generativeai as genai
from google.api_core import retry

# Configure Gemini API
def get_gemini_client_or_model():
    api_key = "AQ.Ab8RN6J1omslkQElVV8XpWp-DtGgEhsUxhYy-KK-u-lZqXk6zg"
    if not api_key:
        print("❌ Error: GOOGLE_API_KEY environment variable not found.")
        print("Please export it in your terminal: export GOOGLE_API_KEY='your_key'")
        exit(1)
        
    try:
        # Try new google-genai SDK
        from google import genai
        print("⚡ Using the modern 'google-genai' SDK...")
        client = genai.Client(api_key=api_key)
        return client, "new_sdk"
    except ImportError:
        # Fallback to old google-generativeai SDK
        import google.generativeai as genai
        print("⚠️ 'google-genai' not installed. Falling back to 'google-generativeai'...")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("models/gemini-3.1-flash-lite")
        return model, "old_sdk"

# Prompt template for P and RAM Workload Dataset
PROMPT_TEMPLATE = """
You are an elite AI data synthesis engineer. I am fine-tuning a local 3B model (Ministral-3B) to make it a workload prediction expert that estimates:
1. The parallelizable fraction 'p' (Amdahl's Law parallelizable fraction, float between 0.0 and 1.0) of a Python script.
2. The estimated peak memory usage 'ram' (in MB, float) of that script.

Your task is to generate exactly 25 diverse, high-quality training examples in JSON format.
This batch (Batch #{batch_num}/8) must focus on: {focus_area}.

### SAFETY AND SECURITY INSTRUCTIONS:
- Generate ONLY clean, safe, standard educational or benchmark Python scripts (e.g. data science, mathematical algorithms, sorting, mock client-server code).
- Do NOT generate any security-sensitive, malicious, or system administration code (avoid subprocess commands, system hacking commands, or registry manipulation).

### CRITICAL RULES:
1. For each example:
   - Instruction: "You are an expert performance engineer. Analyze the provided Python script source code and predict its parallelizable fraction 'p' (0.0 to 1.0) and peak memory usage 'ram' in MB."
   - Input: The source code of a realistic, complete, self-contained Python script workload (e.g. including import statements, allocations, algorithms).
   - Output: A valid JSON string containing only the "p" and "ram" keys. 
     Format: {{"p": <float>, "ram": <float>}}
2. Ensure the code scripts in the inputs are highly realistic, compile-ready scripts representing actual system tasks (data engineering, machine learning, web scraping, mathematical logic, file I/O, etc.).
3. Vary the workloads to show a wide spectrum of parallelization (e.g. from single-threaded script locks to multi-core process pools) and memory overheads (from 16MB to 16384MB).
4. GPU TENSOR SCALING RELATIONSHIP: Teach the model that standard OpenCL synthetic scores significantly underestimate real-world GPU Tensor Core execution scaling. For GPU matrix multiplication and deep learning operations (e.g. PyTorch/TensorFlow scripts with matmul, Conv2d, Linear layers), the model should predict a very high parallelizable fraction 'p' (0.95 to 0.99) and reason that the standard OpenCL synthetic benchmarks do not represent the raw hardware tensor capabilities.

### Format of Each Generated Example:
Output a JSON list with this exact schema for each item:
{{
  "instruction": "You are an expert performance engineer. Analyze the provided Python script source code and predict its parallelizable fraction 'p' (0.0 to 1.0) and peak memory usage 'ram' in MB.",
  "input": "WORKLOAD CODE:\\n```python\\n{{The complete Python code for the workload}}\\n```",
  "output": "{{\\\"p\\\": {{p_value}}, \\\"ram\\\": {{ram_value}}}}"
}}

Return ONLY the raw JSON list of 25 objects. Do not include markdown code block backticks (like ```json).
"""

client_or_model = None
sdk_type = None

@retry.Retry()
def call_gemini(prompt):
    global client_or_model, sdk_type
    if client_or_model is None:
        client_or_model, sdk_type = get_gemini_client_or_model()
        
    if sdk_type == "new_sdk":
        response = client_or_model.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=prompt,
        )
        text = response.text
        if not text:
            raise ValueError("Empty response or safety block triggered (no text returned). Retrying...")
        return text.strip()
    else:
        response = client_or_model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(temperature=0.7)
        )
        text = response.text
        if not text:
            raise ValueError("Empty response or safety block triggered (no text returned). Retrying...")
        return text.strip()

def main():
    global client_or_model, sdk_type
    client_or_model, sdk_type = get_gemini_client_or_model()
    
    # 8 batches of 25 examples = 200 total examples
    batches = [
        {"num": 1, "focus": "Single-threaded CPU-bound algorithms (factorial, fibonacci, search, simple sorting, mathematical iteration). Expected p: very low (0.0 to 0.1), ram: low (16 to 64 MB)"},
        {"num": 2, "focus": "IO-bound tasks without threading (single-threaded scraping, REST API requests, database queries, file writing). Expected p: low-moderate (0.1 to 0.3), ram: low-moderate (32 to 128 MB)"},
        {"num": 3, "focus": "CPU-bound tasks with parallel processing (multiprocessing, concurrent.futures.ProcessPoolExecutor, joblib). Expected p: high (0.8 to 0.99), ram: moderate-high (128 to 1024 MB)"},
        {"num": 4, "focus": "Parallel IO-bound tasks (threading, concurrent.futures.ThreadPoolExecutor, asyncio, multithreaded network requests). Expected p: moderate-high (0.6 to 0.9), ram: moderate (64 to 256 MB)"},
        {"num": 5, "focus": "Data analysis and matrix operations (pandas, numpy, scipy) processing dataframes or arrays. Expected p: moderate-high (0.4 to 0.8), ram: high (256 to 4096 MB)"},
        {"num": 6, "focus": "Machine Learning and Deep Learning (PyTorch, TensorFlow, scikit-learn models training and inference). Expected p: very high (0.95 to 0.99) due to GPU Tensor Core parallelism, specifically teaching that standard OpenCL synthetic benchmarks underestimate target GPU Tensor scaling for dense PyTorch/TensorFlow tensor workloads. ram: very high (1024 to 8192 MB)"},
        {"num": 7, "focus": "Web servers, API frameworks (Flask, FastAPI, Django) with multi-worker configurations. Expected p: moderate-high (0.5 to 0.85), ram: moderate (128 to 512 MB)"},
        {"num": 8, "focus": "Mixed workload scripts combining heavy text parsing (regex, json), custom algorithms, and system commands. Expected p: mixed (0.3 to 0.7), ram: mixed (64 to 1024 MB)"}
    ]
    
    # Sort batches by number to run in chronological order
    batches = sorted(batches, key=lambda x: x["num"])
    
    # Destination paths
    dest_dir = os.path.join(os.path.dirname(__file__), "ministral")
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, "workload_dataset.json")
    partial_path = os.path.join(dest_dir, "workload_dataset_partial.json")
    
    all_examples = []
    completed_batch_numbers = []
    
    # Check if a partial file exists to resume progress
    if os.path.exists(partial_path):
        try:
            with open(partial_path, 'r', encoding='utf-8') as f:
                checkpoint = json.load(f)
            if isinstance(checkpoint, dict) and "examples" in checkpoint and "completed_batch_numbers" in checkpoint:
                all_examples = checkpoint["examples"]
                completed_batch_numbers = checkpoint["completed_batch_numbers"]
                print(f"🔄 Resuming from checkpoint. Loaded {len(completed_batch_numbers)} completed batches (Total {len(all_examples)} examples).")
        except Exception as e:
            print(f"⚠️ Failed to load checkpoint: {e}. Starting fresh.")
            all_examples = []
            completed_batch_numbers = []
            
    print("🧠 Starting/Resuming workload dataset generation with Gemini...")
    
    for b in batches:
        b_num = b["num"]
        if b_num in completed_batch_numbers:
            print(f"⏭️ Skipping Batch {b_num}/{len(batches)} (Already completed)")
            continue
            
        print(f"📦 Generating Batch {b_num}/{len(batches)} (Focus: {b['focus']})...")
        prompt = PROMPT_TEMPLATE.format(batch_num=b_num, focus_area=b['focus'])
            
        while True:
            try:
                raw_response = call_gemini(prompt)
                
                # Clean response of potential markdown wrapping
                if raw_response.startswith("```json"):
                    raw_response = raw_response.split("```json")[1].split("```")[0].strip()
                elif raw_response.startswith("```"):
                    raw_response = raw_response.split("```")[1].split("```")[0].strip()
                    
                parsed_json = json.loads(raw_response)
                if isinstance(parsed_json, list):
                    all_examples.extend(parsed_json)
                    completed_batch_numbers.append(b_num)
                    
                    print(f"✅ Successfully added {len(parsed_json)} examples. (Total: {len(all_examples)})")
                    
                    # Save checkpoint
                    checkpoint_data = {
                        "completed_batch_numbers": completed_batch_numbers,
                        "examples": all_examples
                    }
                    with open(partial_path, 'w', encoding='utf-8') as f:
                        json.dump(checkpoint_data, f, indent=2)
                        
                    # Respect rate limits (15s delay between queries)
                    print("⏳ Sleeping 15s before next batch...")
                    time.sleep(15.0)
                    break
                else:
                    raise ValueError("Response was not a JSON list")
            except Exception as e:
                print(f"❌ Failed to process batch {b_num}: {e}")
                print("⏳ Retrying same batch in 15 seconds...")
                time.sleep(15.0)
        
    # Final save
    print("\n💾 Saving final dataset file...")
    with open(dest_path, 'w', encoding='utf-8') as f:
        json.dump(all_examples, f, indent=2)
    print(f"✅ Saved directly to: {dest_path}")
    
    # Delete checkpoint file
    if os.path.exists(partial_path):
        os.remove(partial_path)
        print("🗑️ Removed temporary checkpoint file.")
        
    print(f"\n🎉 Workload Dataset Generation Complete! Generated {len(all_examples)} examples for SFT.")

if __name__ == "__main__":
    main()
