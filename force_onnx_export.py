# force_onnx_export.py
import os
import torch
from transformers import AutoTokenizer, AutoModel

def main():
    # pull the clean, raw HF bert architecture directly, bypassing SentenceTransformer wrapper bugs
    model_id = "sentence-transformers/all-MiniLM-L6-v2"
    output_dir = "all-MiniLM-L6-v2-onnx"
    
    print(f"📦 Downloading clean base model files from Hugging Face Hub...")
    # This ignores broken local SentenceTransformer class cache cache structure
    tokenizer = AutoTokenizer.from_pretrained(model_id, force_download=True)
    model = AutoModel.from_pretrained(model_id, force_download=True)
    
    os.makedirs(output_dir, exist_ok=True)
    onnx_model_path = os.path.join(output_dir, "model.onnx")
    
    print("⚡ Tracing model architecture tensors and creating dynamic axes...")
    dummy_text = "Stabilizing financial analytics pipeline configurations."
    inputs = tokenizer(dummy_text, return_tensors="pt")
    
    # Trace the true underlying BERT execution graph 
    torch.onnx.export(
        model,
        args=(inputs['input_ids'], inputs['attention_mask'], inputs.get('token_type_ids')),
        f=onnx_model_path,
        input_names=['input_ids', 'attention_mask', 'token_type_ids'],
        output_names=['last_hidden_state', 'pooler_output'],
        dynamic_axes={
            'input_ids': {0: 'batch_size', 1: 'sequence_length'},
            'attention_mask': {0: 'batch_size', 1: 'sequence_length'},
            'token_type_ids': {0: 'batch_size', 1: 'sequence_length'},
            'last_hidden_state': {0: 'batch_size', 1: 'sequence_length'}
        },
        opset_version=14
    )
    
    # Save the configuration layout parameters alongside weights for runtime parsing
    tokenizer.save_pretrained(output_dir)
    model.config.save_pretrained(output_dir)
    print(f"🎉 [SUCCESS] Optimized ONNX parameters written cleanly to: {output_dir}/")

if __name__ == "__main__":
    main()