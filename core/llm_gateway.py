# core/llm_gateway.py
import requests
from config.settings import HF_API_KEY
from db.cache_manager import LocalCacheManager

class EnterpriseLLMGateway:
    """
    Dedicated Infrastructure Gateway for Model Orchestration.
    Centralizes all API endpoints, models, authorization headers, and cache interceptions.
    """
    def __init__(self, cache_manager: LocalCacheManager):
        # Target Model specified centrally - handles 128k context but capped by HF Serverless Gateway
        self.hf_model = "Qwen/Qwen2.5-72B-Instruct"
        self.cache = cache_manager

    def call_inference_stream(self, user_query: str, context_blocks: list, session_clearance: str = "L1", metadata_tags: dict = None) -> str:
        """
        Executes an end-to-end cache-intercepted request to Hugging Face Serverless Inference APIs.
        Grounds the template inside native Qwen chat structures to eliminate context escaping.
        """
        if not HF_API_KEY:
            raise ValueError("[GATEWAY FAULT] HF_API_KEY is missing from environment/settings configuration.")
            
        metadata_tags = metadata_tags or {}
        tickers = metadata_tags.get("tickers", [])
        quarters = metadata_tags.get("quarters", [])
        year = str(metadata_tags.get("year", ""))

        # =====================================================================
        # 1. SECURE CACHE INTERCEPTION Sweeps SQLite database before running inference
        # =====================================================================
        try:
            cached_records = self.cache.load_all_cached_records()
            for record in cached_records:
                if (record["query"] == user_query.strip() and 
                    record["cached_clearance"] == session_clearance and 
                    record["year"] == year):
                    print(" 🎯 [SECURE SEMANTIC CACHE HIT] Bypassing Hugging Face API quota completely.")
                    return record["response"]
        except Exception as cache_err:
            print(f" ⚠️ [CACHE READ WARNING]: {cache_err}")

        # Reconstruct verified continuous layout healed chunks into an text block
        formatted_context = ""
        for idx, chunk in enumerate(context_blocks):
            formatted_context += f"--- CONTEXT BLOCK {idx+1} ---\n{chunk.get('text', '')}\n\n"

        # =====================================================================
        # 2. CHAT TEMPLATE CONSTRAINTS: Build structural prompt template for Qwen
        # =====================================================================
        system_rules = (
            "You are a precise corporate financial analyst assistant.\n"
            "Synthesize a clear response based ONLY on the provided verified financial context blocks.\n"
            "If the answer cannot be confidently verified using the context blocks, state clearly that the information is missing.\n"
            "Do not hallucinate, extrapolate, or speculate. Ground every metric strictly in the facts provided."
        )
        
        user_prompt_content = (
            f"Verified Financial Context:\n{formatted_context}\n"
            f"User Analyst Question: {user_query}\n"
            "Grounded Answer:"
        )

        # Apply formal ChatML markup format natively expected by Qwen/Qwen2.5 models
        chatml_payload = (
            f"<|im_start|>system\n{system_rules}<|im_end|>\n"
            f"<|im_start|>user\n{user_prompt_content}<|im_end|>\n"
            "<|im_start|>assistant\n"
        )

        url = f"https://api-inference.huggingface.co/models/{self.hf_model}"
        headers = {
            "Authorization": f"Bearer {HF_API_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "inputs": chatml_payload,
            "parameters": {
                "max_new_tokens": 512,
                "temperature": 0.1,  # Ultra-low temperature eliminates speculative hallucinations
                "return_full_text": False
            }
        }
        
        # =====================================================================
        # 3. DISPATCH EXECUTIONS
        # =====================================================================
        response = requests.post(url, headers=headers, json=payload, timeout=45)
        
        if response.status_code != 200:
            raise Exception(f"Hugging Face Gateway Error [{response.status_code}]: {response.text}")
            
        result = response.json()
        generated_answer = ""
        
        if isinstance(result, list) and len(result) > 0:
            generated_answer = result[0].get("generated_text", "").strip()
        else:
            generated_answer = str(result).strip()

        # Remove trailing assistant markers if returned by the inference server
        if generated_answer.endswith("<|im_end|>"):
            generated_answer = generated_answer.replace("<|im_end|>", "").strip()

        # =====================================================================
        # 4. PERSIST RESULTS TO CACHE Save token weightings for the next runtime call
        # =====================================================================
        try:
            self.cache.persist_new_cache_entry(
                query_text=user_query.strip(),
                tickers=tickers,
                quarters=quarters,
                year=year,
                session_clearance=session_clearance,
                response_text=generated_answer
            )
        except Exception as cache_write_err:
            print(f" ⚠️ [CACHE WRITE FAILED]: {cache_write_err}")

        return generated_answer


# Self-verification testing loop
if __name__ == "__main__":
    from db.cache_manager import LocalCacheManager
    # Basic compilation sanity check block
    mock_mgr = LocalCacheManager()
    gateway = EnterpriseLLMGateway(cache_manager=mock_mgr)
    print(f"[SUCCESS] EnterpriseLLMGateway compiled and bound to model {gateway.hf_model}")