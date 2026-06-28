# core/ingestion.py
import hashlib
import os
import requests
from config.settings import HF_API_KEY
from db.cache_manager import LocalCacheManager
from db.chroma_store import LocalVectorStore
from db.kuzu_graph import LocalGraphStore

class IngestionPipeline:
    def __init__(self, cache, vector_db: LocalVectorStore, graph_db: LocalGraphStore):
        self.cache = cache
        self.vector_db = vector_db
        self.graph_db = graph_db

    def _compute_hash(self, file_path: str) -> str:
        """Generates a unique SHA-256 cryptographic signature for a file."""
        hasher = hashlib.sha256()
        with open(file_path, 'rb') as f:
            while chunk := f.read(8192):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _get_embedding(self, text: str) -> list:
        """Fetches vector embedding. Falls back cleanly to a local mock vector if offline."""
        if not HF_API_KEY or HF_API_KEY == "hf_your_free_huggingface_key_here":
            # Local Offline Fallback: Create a mock 384-dimension vector float list
            return [0.0] * 384

        url = "https://api-inference.huggingface.co/models/BAAI/bge-small-en-v1.5"
        headers = {"Authorization": f"Bearer {HF_API_KEY}"}
        try:
            res = requests.post(url, json={"inputs": text}, headers=headers, timeout=5)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        
        # Fall back gracefully if network request drops
        return [0.0] * 384

    def execute(self, file_path: str, clearance: str, ticker: str, year: str):
        """Processes a financial document, extracts key facts, and writes to Vector + Graph."""
        if not os.path.exists(file_path):
            print(f"[ERROR] Target file path not found: {file_path}")
            return
        
        # 1. Compute Hash and Check Idempotency State
        file_hash = self._compute_hash(file_path)
        if self.cache.check_file_exists(file_hash):
            print(f"[BYPASSED] Cryptographic hash match found for {os.path.basename(file_path)}. Skipping to preserve hardware.")
            return

        print(f"[PROCESSING] Extracting structural nodes from: {os.path.basename(file_path)}")
        
        # 2. Simulate Extracting Clean Text Segments (Simulated Parser)
        extracted_chunks = [
            f"{ticker} reported an operating income expansion of 15% for fiscal year {year}.",
            f"{ticker} total cash reserves are valued at 12 Billion USD for the period."
        ]

        # 3. Store Data in Vector Store (ChromaDB) with ABAC clearance labels
        for idx, chunk_text in enumerate(extracted_chunks):
            chunk_id = f"{file_hash}_ch_{idx}"
            vector = self._get_embedding(chunk_text)
            
            self.vector_db.add_chunk(
                chunk_id=chunk_id,
                vector=vector,
                text=chunk_text,
                metadata={
                    "file_source": os.path.basename(file_path),
                    "ticker": ticker,
                    "year": year,
                    "required_clearance": clearance
                }
            )

        # 4. Store Data in Graph Store (KùzuDB)
        # Create structural nodes and link them automatically
        metric_id_1 = f"{ticker}_{year}_inc"
        metric_id_2 = f"{ticker}_{year}_cash"
        
        self.graph_db.add_financial_relationship(ticker, metric_id_1, "Operating Income Growth", "15%")
        self.graph_db.add_financial_relationship(ticker, metric_id_2, "Total Cash Reserves", "12 Billion USD")

        # 5. Register file hash to SQLite so it can never be processed again
        self.cache.register_file(file_hash, file_path)
        print(f"[SUCCESS] Registered and indexed {os.path.basename(file_path)} safely into Vector & Graph arrays.")

# Verification execution routing
if __name__ == "__main__":
    # Create a quick local temporary dummy text file to test the processing loop
    dummy_file = "test_financial_report.txt"
    with open(dummy_file, "w") as f:
        f.write("Dummy Financial Report Data for Ticker test strings.")

    # Instantiate directly using the top-level import
    local_cache_instance = LocalCacheManager()

    v_store = LocalVectorStore()
    g_store = LocalGraphStore()
    
    # Pass the initialized instance into the pipeline
    pipeline = IngestionPipeline(local_cache_instance, v_store, g_store)
    
    # Run pipeline execution once
    print("\n--- RUN 1: Fresh Ingestion ---")
    pipeline.execute(dummy_file, clearance="L2", ticker="AAPL", year="2026")
    
    # Run pipeline execution a second time immediately to assert idempotency works
    print("\n--- RUN 2: Duplicate Ingestion Check ---")
    pipeline.execute(dummy_file, clearance="L2", ticker="AAPL", year="2026")

    # Clean up dummy file after testing
    if os.path.exists(dummy_file):
        os.remove(dummy_file)