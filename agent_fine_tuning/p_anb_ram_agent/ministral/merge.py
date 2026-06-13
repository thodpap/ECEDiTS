import os
import gc
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    base_model_name = "unsloth/Qwen2.5-7B-Instruct"
    adapter_path = os.path.join(base_dir, "hardware_adapter")
    merged_path = os.path.join(base_dir, "merged_model")

    print("Loading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)

    print("Loading base model in bfloat16 on CPU (device_map='cpu') with low_cpu_mem_usage...")
    base_model = AutoModelForCausalLM.from_pretrained(
        base_model_name,
        torch_dtype=torch.bfloat16,
        device_map="cpu",
        low_cpu_mem_usage=True
    )

    print("Merging adapters with base model...")
    peft_model = PeftModel.from_pretrained(base_model, adapter_path)
    merged_model = peft_model.merge_and_unload()

    print(f"Saving merged model to {merged_path}...")
    merged_model.save_pretrained(merged_path)
    tokenizer.save_pretrained(merged_path)
    print("🎉 Model merged and saved successfully!")

if __name__ == "__main__":
    main()
