import os
import json
import torch

# Disable Rust-based fast downloader if it gets stuck, and force stable synchronous downloads
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
os.environ["UNSLOTH_STABLE_DOWNLOADS"] = "1"

try:
    from unsloth import FastLanguageModel
    UNSLOTH_AVAILABLE = True
except ImportError:
    UNSLOTH_AVAILABLE = False
    print("Warning: Unsloth not installed. Falling back to standard Hugging Face PEFT/TRL.")

from datasets import Dataset
from trl import SFTTrainer, SFTConfig

if not UNSLOTH_AVAILABLE:
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training


def main():
    dataset_path = os.path.join(os.path.dirname(__file__), "hardware_dataset.json")
    if not os.path.exists(dataset_path):
        print(f"Error: Dataset {dataset_path} not found. Run prepare_dataset.py first.")
        return
        
    with open(dataset_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    dataset = Dataset.from_list(data)

    max_seq_length = 2048
    # Using the Unsloth open pre-quantized 4-bit variant
    base_model_name = "unsloth/Ministral-3-3B-Instruct-2512-unsloth-bnb-4bit" 

    print("Loading model and tokenizer...")
    if UNSLOTH_AVAILABLE:
        print(f"🚀 Loading {base_model_name} using Unsloth...")
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name = base_model_name,
            max_seq_length = max_seq_length,
            dtype = None,
            load_in_4bit = True,
        )

        model = FastLanguageModel.get_peft_model(
            model,
            r = 16,
            target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                              "gate_proj", "up_proj", "down_proj"],
            lora_alpha = 16,
            lora_dropout = 0,
            bias = "none",
            use_gradient_checkpointing = "unsloth",
            random_state = 3407,
        )
    else:
        print(f"Loading {base_model_name} using standard Transformers/PEFT...")
        tokenizer = AutoTokenizer.from_pretrained(base_model_name)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
            
        model = AutoModelForCausalLM.from_pretrained(
            base_model_name,
            device_map="auto",
            torch_dtype=torch.float16,
        )
        model = prepare_model_for_kbit_training(model)
        peft_config = LoraConfig(
            r=16,
            lora_alpha=16,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
            lora_dropout=0.1,
            bias="none",
            task_type="CAUSAL_LM"
        )
        model = get_peft_model(model, peft_config)

    # Format prompts using the tokenizer's official chat template (highly robust for Ministral)
    def format_prompts(examples):
        prompts = []
        for inst, inp, out in zip(examples['instruction'], examples['input'], examples['output']):
            messages = [
                {"role": "system", "content": inst},
                {"role": "user", "content": inp},
                {"role": "assistant", "content": out}
            ]
            text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=False)
            prompts.append(text)
        return {"text": prompts}

    dataset = dataset.map(format_prompts, batched=True)

    print("Configuring Trainer...")
    trainer = SFTTrainer(
        model = model,
        tokenizer = tokenizer,
        train_dataset = dataset,
        args = SFTConfig(
            dataset_text_field = "text",
            max_seq_length = max_seq_length,
            dataset_num_proc = 2,
            packing = False,
            per_device_train_batch_size = 8,
            gradient_accumulation_steps = 24,
            warmup_steps = 5,
            num_train_epochs = 0.1,
            learning_rate = 2e-4,
            fp16 = not torch.cuda.is_bf16_supported(),
            bf16 = torch.cuda.is_bf16_supported(),
            logging_steps = 1,
            optim = "adamw_8bit",
            weight_decay = 0.0001,
            lr_scheduler_type = "linear",
            seed = 3407,
            output_dir = "outputs",
        ),
    )

    print("Starting fine-tuning...")
    trainer.train()
    print("Fine-tuning completed successfully!")

    adapter_path = os.path.join(os.path.dirname(__file__), "hardware_adapter")
    print(f"Saving PEFT adapters to {adapter_path}...")
    model.save_pretrained(adapter_path)
    tokenizer.save_pretrained(adapter_path)

    if UNSLOTH_AVAILABLE:
        gguf_dir = os.path.join(os.path.dirname(__file__), "gguf_output")
        print(f"Exporting merged model to GGUF format at {gguf_dir}...")
        model.save_pretrained_gguf(
            gguf_dir, 
            tokenizer, 
            quantization_method = "q4_k_m"
        )
        print("GGUF exported successfully!")
    else:
        print("Unsloth is not available, so automatic GGUF compilation was skipped.")

if __name__ == "__main__":
    main()
