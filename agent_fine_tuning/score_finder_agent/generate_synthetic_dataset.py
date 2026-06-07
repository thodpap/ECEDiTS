import os
import json
import time
import google.generativeai as genai
from google.api_core import retry

# Configure Gemini API
def get_gemini_client_or_model():
    api_key = "AQ.Ab8RN6J1omslkQElVV8XpWp-DtGgEhsUxhYy-KK-u-lZqXk6zg" # os.getenv("GOOGLE_API_KEY")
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

# Batch prompt template
PROMPT_TEMPLATE = """
You are an elite AI data synthesis engineer. I am fine-tuning a local 3B model (Ministral-3B) to make it an expert hardware name normalization agent.

Your task is to generate 25 diverse, high-quality training examples in JSON format.
This batch (Batch #{batch_num}/32) must focus on: {focus_area}.

### CRITICAL RULES:
1. DO NOT include benchmark scores anywhere in the CANDIDATES list or the output JSON.
2. The CANDIDATES list must consist of exactly 15 raw canonical names (one target match and 14 close distractors).
3. The output JSON must strictly only contain the "name" key. No comment, no score, no other keys.
   Format: {{"name": "<exact canonical name from candidates list>"}}

Include a wide variety of hardware models, including desktop, laptop, server, and workstation CPUs and GPUs (Intel Core/Xeon, AMD Ryzen/EPYC, NVIDIA GeForce/RTX/Ada, and Apple M-series—focusing heavily on newer post-2023 models like RTX 50, Xeon 6, EPYC 9005, and Apple M3/M4 since the local model's knowledge cutoff is 2023).

### Typo Categories to Generate (Model must learn to resolve these):
1. Shorthand/Slashes: e.g., "78x3d" (matches AMD Ryzen 7 7800X3D) or "13700k" (matches Intel Core i7-13700K).
2. Missing digits: e.g., "rtx 500 ada" (matches NVIDIA RTX 5000 Ada Generation) or "epyc 935" (matches AMD EPYC 9535).
3. Extra digits: e.g., "epyc 99965" (matches AMD EPYC 9965).
4. Transpositions: e.g., "xeon 6774x" (matches Intel Xeon 674X).
5. Keyboard fat-fingers: e.g., "epyc 98q45" (matches AMD EPYC 9845).
6. Spacing/Punctuation/Squishing: e.g., "xeon platinum8 558p" (matches Intel Xeon Platinum 8558P) or "ryznethreadripper7970x" (matches AMD Ryzen Threadripper 7970X).

### Format of Each Generated Example:
Output a JSON list with this exact schema for each item:
{{
  "instruction": "You are an elite hardware matching engine. Your goal is to map a user's hardware query to the correct canonical name from the provided database snippet. RULES:\\n1. Exact match on model number and suffix (K, KF, X, X3D) is mandatory if it exists.\\n2. Resolve typos, abbreviations, and character transpositions.",
  "input": "USER QUERY: '{{A query containing a realistic typo/shorthand/abbreviation}}'\\n\\nCANDIDATES:\\n{{15 rows of realistic candidate names, where ONE is the correct target match and 14 are close distractors}}",
  "output": "{{\\\"name\\\": \\\"{{The exact canonical name from the candidates list}}\\\"}}"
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
        # Target gemini-3.1-flash-lite as requested
        response = client_or_model.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=prompt,
        )
        return response.text.strip()
    else:
        response = client_or_model.generate_content(
            prompt,
            generation_config=google.generativeai.types.GenerationConfig(temperature=0.7)
        )
        return response.text.strip()

def main():
    global client_or_model, sdk_type
    client_or_model, sdk_type = get_gemini_client_or_model()
    
    # 32 batches of 25 examples = 800 total examples
    batches = [
        {"num": 1, "focus": "Intel Core Desktop CPUs (12th, 13th, 14th gen K/KF/KS Core i5/i7/i9)"},
        {"num": 2, "focus": "Intel Core Ultra Desktop CPUs (Series 2 - e.g., Ultra 9 285K, Ultra 7 265K, Ultra 5 245K)"},
        {"num": 3, "focus": "Intel Core Laptop / Mobile CPUs (H, HX, U series i5/i7/i9)"},
        {"num": 4, "focus": "Intel Core Ultra Laptop / Mobile CPUs (Series 1 & 2 - e.g. Ultra 7 155H, Ultra 7 258V)"},
        {"num": 5, "focus": "AMD Ryzen Desktop CPUs (5000, 7000, 9000 series Ryzen 5, 7, and 9)"},
        {"num": 6, "focus": "AMD Ryzen X3D Gaming CPUs (Ryzen 7 5800X3D, 7 7800X3D, 9 7900X3D, 7 9800X3D, 9 9950X3D)"},
        {"num": 7, "focus": "AMD Ryzen Mobile & APU processors (U/HS series and new Ryzen AI 9 mobile chips)"},
        {"num": 8, "focus": "Intel Xeon Scalable Enterprise CPUs (Silver, Gold, Platinum 3rd, 4th, and 5th generation)"},
        {"num": 9, "focus": "Intel Xeon 6 Server processors (6900 and 6700 series - e.g., Xeon 6980P)"},
        {"num": 10, "focus": "Intel Xeon Workstation processors (Xeon W-2400 and W-3400 series)"},
        {"num": 11, "focus": "AMD EPYC 9004 Server processors (Rome, Genoa, Bergamo, Genoa-X)"},
        {"num": 12, "focus": "AMD EPYC 9005 Server processors (new Turin series - e.g., EPYC 9965, 9755, 9655)"},
        {"num": 13, "focus": "AMD EPYC Embedded processors (EPYC 8004 and 9004 Embedded)"},
        {"num": 14, "focus": "NVIDIA GeForce RTX 30 Series Gaming GPUs (RTX 3060, 3070, 3080, 3090 and Ti models)"},
        {"num": 15, "focus": "NVIDIA GeForce RTX 40 Series Desktop GPUs (RTX 4060, 4070, 4080, 4090, and Super cards)"},
        {"num": 16, "focus": "NVIDIA GeForce RTX 40 Series Laptop GPUs (RTX 4050/4060/4070/4080/4090 Laptop)"},
        {"num": 17, "focus": "NVIDIA GeForce RTX 50 Series Gaming & Laptop GPUs (RTX 5090, 5080, 5070, 5060)"},
        {"num": 18, "focus": "NVIDIA RTX Ada Generation Workstation & Server GPUs (RTX 4000/5000/6000/8000 Ada)"},
        {"num": 19, "focus": "Apple M1 & M2 Silicon family (Base, Pro, Max, and Ultra variants)"},
        {"num": 20, "focus": "Apple M3 & M4 Silicon family (Base, Pro, Max, and Ultra variants)"},
        {"num": 21, "focus": "Legacy AMD Ryzen Threadripper CPUs (Threadripper 1900X, 2990WX, 3970X)"},
        {"num": 22, "focus": "AMD Ryzen Threadripper PRO Workstation CPUs (5000WX and 7000WX series)"},
        {"num": 23, "focus": "Mixed brand confusion & extreme typos (e.g. user writing 'intel rtx', 'nvidia ryzen', or highly squished names)"},
        {"num": 24, "focus": "Common shorthand, slang, and model aliases (e.g. user writing '78x3d', '137k', '4090', 'm4max', 'turin epyc', 'xeon 6')"},
        {"num": 25, "focus": "New AMD EPYC 9005 & Embedded Server CPUs and benchmark failure corrections (Zen 4/5 models: EPYC 9965, 9755, 9655, 9535, 9575F, 9684X, 9B45, 9565, 9J14, 9V74, 9R14 and embedded equivalents. Typos like: epyc9b45, epyc emedded 9755, epyc 9555 emb, epyc 9j14, epycembedded9654p, epyc 9r14, epyc 9754 emb)"},
        {"num": 26, "focus": "New NVIDIA RTX 50 Series & RTX Ada Workstation GPUs and benchmark failure corrections (RTX 5090, 5080, 5070 Ti, 5060, RTX 5000 Ada, RTX 4000 Ada. Typos like: rtx 500 ada, rtx 0570 ti, rtx 080 lptp, rtx 5006 lptp, rtx050, rtx a2000 laptop, arc b370/b390)"},
        {"num": 27, "focus": "Intel Xeon 6 & Platinum Server CPUs and benchmark failure corrections (Xeon 6 6980P, 674X, 6781P, Xeon Platinum 8558P. Typos like: xen 6781p, xeon 69x, xeon 6747p, xeon platinum8 558p, xeon 6774x, xeon 6741p)"},
        {"num": 28, "focus": "AMD Ryzen Threadripper & Threadripper PRO CPUs and core count confusion (Threadripper 9960X 24-Cores, 7980X. Typos like: ryzen threadripper 9960x 4 cores, ryzen threadripper 798x0)"},
        {"num": 29, "focus": "Transposition and extreme spelling errors in high-end EPYC/Xeon names (resolving typo queries like epyc9357f, epyc 9725f, epyc 7736, epyc 6743, epyc 9d25, epyc 93155p, epyc 9454p, epyc 945emb, epyc 9554p, epyc 9474f)"},
        {"num": 30, "focus": "GPU naming and mobile suffix mismatch corrections (resolving typos/confusions like rtx050 mobile, rtx 3050 lptp, gtx 1660 super, gtx 1080 mobiel, arc b370 mobile, arc b390 laptop)"},
        {"num": 31, "focus": "Apple Silicon M3 & M4 (Base, Pro, Max, Ultra) naming and core configuration resolving (typos like m4max, apple m3ultra, m3 max 16 core, apple m4 pro)"},
        {"num": 32, "focus": "Intel Core Ultra Series 2 Arrow Lake & Lunar Lake naming structures (Ultra 9 285K, Ultra 7 265K, Ultra 5 245K, Ultra 7 258V, resolving typos like ultra 9 285, core ultra 7 265, ultra 7 258v)"}
    ]
    
    all_examples = []
    
    print("🧠 Starting synthetic dataset generation with Gemini...")
    
    for b in batches:
        print(f"📦 Generating Batch {b['num']}/{len(batches)} (Focus: {b['focus']})...")
        prompt = PROMPT_TEMPLATE.format(batch_num=b['num'], focus_area=b['focus'])
        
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
                    print(f"✅ Successfully added {len(parsed_json)} examples. (Total: {len(all_examples)})")
                    
                    # Respect 4 QPM rate limit (15s delay between queries)
                    print("⏳ Sleeping 15s before next batch...")
                    time.sleep(15.0)
                    break
                else:
                    raise ValueError("Response was not a JSON list")
            except Exception as e:
                print(f"❌ Failed to process batch {b['num']}: {e}")
                print("⏳ Retrying same batch in 15 seconds...")
                time.sleep(15.0)
        
    # Define destination paths
    dest_paths = [
        os.path.join(os.path.dirname(__file__), "ministral/hardware_dataset.json"),
        os.path.join(os.path.dirname(__file__), "qwen2.5/hardware_dataset.json")
    ]
    
    print("\n💾 Saving dataset files...")
    for path in dest_paths:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(all_examples, f, indent=2)
        print(f"✅ Saved directly to: {path}")
        
    print(f"\n🎉 Dataset Generation Complete! Generated {len(all_examples)} examples for both models.")

if __name__ == "__main__":
    main()
