import os
import json
import torch
from datasets import Dataset
from transformers import AutoTokenizer, BitsAndBytesConfig, Mistral3ForConditionalGeneration
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, PeftModel
from trl import SFTTrainer, SFTConfig

def main():
    dataset_path = os.path.join(os.path.dirname(__file__), "hardware_dataset.json")
    if not os.path.exists(dataset_path):
        print(f"Error: Dataset {dataset_path} not found. Run prepare_dataset.py first.")
        return
        
    with open(dataset_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    dataset = Dataset.from_list(data)
    
    max_seq_length = 4096
    base_model_name = "unsloth/Ministral-3-3B-Instruct-2512"
    
    print("Loading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
        
    # Format prompts using the tokenizer's official chat template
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

    print("Loading base model in 4-bit QLoRA...")
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
        bnb_4bit_use_double_quant=True,
    )
    
    model = Mistral3ForConditionalGeneration.from_pretrained(
        base_model_name,
        quantization_config=bnb_config,
        device_map="auto",
    )
    
    model = prepare_model_for_kbit_training(model)
    
    peft_config = LoraConfig(
        r=16,
        lora_alpha=16,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM"
    )
    model = get_peft_model(model, peft_config)

    print("Configuring Trainer...")
    trainer = SFTTrainer(
        model = model,
        processing_class = tokenizer,
        train_dataset = dataset,
        args = SFTConfig(
            dataset_text_field = "text",
            max_length = max_seq_length,
            dataset_num_proc = 2,
            packing = False,
            per_device_train_batch_size = 4,
            gradient_accumulation_steps = 8,
            warmup_steps = 5,
            num_train_epochs = 0.02,
            learning_rate = 2e-4,
            fp16 = not torch.cuda.is_bf16_supported(),
            bf16 = torch.cuda.is_bf16_supported(),
            logging_steps = 1,
            optim = "adamw_8bit",
            weight_decay = 0.01,
            lr_scheduler_type = "linear",
            seed = 3407,
            output_dir = "outputs",
            report_to = "none",
        ),
    )

    print("Starting fine-tuning...")
    trainer.train()
    print("Fine-tuning completed successfully!")

    adapter_path = os.path.join(os.path.dirname(__file__), "hardware_adapter")
    print(f"Saving PEFT adapters to {adapter_path}...")
    model.save_pretrained(adapter_path)
    tokenizer.save_pretrained(adapter_path)

    # 16-bit merge
    print("Exporting model requires merging. Loading base model in 16-bit...")
    base_model_16b = Mistral3ForConditionalGeneration.from_pretrained(
        "unsloth/Ministral-3-3B-Instruct-2512",
        torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
        device_map="cpu"
    )
    
    print("Merging adapters with base model...")
    peft_model = PeftModel.from_pretrained(base_model_16b, adapter_path)
    merged_model = peft_model.merge_and_unload()
    
    merged_path = os.path.join(os.path.dirname(__file__), "merged_model")
    print(f"Saving merged model to {merged_path}...")
    merged_model.save_pretrained(merged_path)
    tokenizer.save_pretrained(merged_path)
    print("Model merged and saved successfully!")

if __name__ == "__main__":
    main()
