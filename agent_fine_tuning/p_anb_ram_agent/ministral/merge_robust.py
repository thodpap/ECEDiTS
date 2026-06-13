import os
import gc
import torch
import shutil
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    base_model_name = "unsloth/Qwen2.5-7B-Instruct"
    adapter_path = os.path.join(base_dir, "hardware_adapter")
    merged_path = os.path.join(base_dir, "merged_model")

    print("Cleaning up old merged_model directory...")
    if os.path.exists(merged_path):
        shutil.rmtree(merged_path)
    os.makedirs(merged_path, exist_ok=True)

    print("Loading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)

    print("Loading base model directly onto CUDA (device_map='cuda') in float16...")
    base_model = AutoModelForCausalLM.from_pretrained(
        base_model_name,
        torch_dtype=torch.float16,
        device_map="cuda",
    )

    print("Merging adapters with base model...")
    peft_model = PeftModel.from_pretrained(base_model, adapter_path)
    merged_model = peft_model.merge_and_unload()

    print(f"Saving merged model directly to {merged_path} with sharding...")
    merged_model.save_pretrained(merged_path, max_shard_size="2GB")
    tokenizer.save_pretrained(merged_path)

    # Clear memory
    del base_model
    del peft_model
    del merged_model
    gc.collect()
    torch.cuda.empty_cache()
    print("🎉 Model merged and saved successfully!")

if __name__ == "__main__":
    main()
