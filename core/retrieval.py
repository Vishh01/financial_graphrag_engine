# core/retrieval.py
import re
import numpy as np
import tiktoken  # Required: pip install tiktoken
from sentence_transformers import CrossEncoder
from rank_bm25 import RankBM25Okapi
from db.chroma_store import LocalVectorStore
from db.graph import LocalGraphStore

class AdvancedHybridRerankRetriever:
    def __init__(self, vector_db: LocalVectorStore, graph_db: LocalGraphStore):
        self.vector_db = vector_db
        self.graph_db = graph_db
        
        # Local production-grade cross-encoder for semantic reranking
        self.reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
        
        # Initialize token counter aligned with standard text window rules
        self.tokenizer = tiktoken.get_encoding("cl100k_base")

    def _extract_dynamic_entities(self, query_text: str) -> tuple:
        """DYNAMIC PARSING LAYER: Corrects typos and extracts multi-quarter metadata fields."""
        text_clean = query_text.lower().strip()
        tickers = []

        fuzz_rules = {
            "apple": "AAPL", "aplle": "AAPL", "appleq2": "AAPL", "aple": "AAPL",
            "nvidia": "NVDA", "nvda": "NVDA", "nvdia": "NVDA", "nvid": "NVDA",
            "microsoft": "MSFT", "msft": "MSFT", "micro": "MSFT", "msoft": "MSFT"
        }
        
        for key, assigned_ticker in fuzz_rules.items():
            if key in text_clean:
                if assigned_ticker not in tickers:
                    tickers.append(assigned_ticker)

        raw_words = re.findall(r'\b[a-z]{2,5}\b', text_clean)
        for word in raw_words:
            if word in fuzz_rules:
                continue
            if word not in ["year", "file", "term", "show", "find", "with", "from", "what", "data", "info", "compare"]:
                val = word.upper()
                if val not in tickers:
                    tickers.append(val)

        year_match = re.search(r'\b(20[0-9]{2})\b', text_clean)
        year = year_match.group(1) if year_match else None

        # Extract quarters natively to preserve perfect multi-quarter recall
        quarters = []
        found_quarters = re.findall(r'\b(q[1-4])\b', text_clean)
        for q in found_quarters:
            val = q.upper()
            if val not in quarters:
                quarters.append(val)

        prompt_requests_internal = False
        if any(sec in text_clean for sec in ["internal", "secret", "l2", "private", "confidential"]):
            prompt_requests_internal = True

        return tickers, year, quarters, prompt_requests_internal

    def _reciprocal_rank_fusion(self, dense_results, bm25_results, k=60) -> list:
        """Merges vectors and keywords using Reciprocal Rank Fusion."""
        rrf_scores = {}
        chunks_map = {}

        for rank, chunk in enumerate(dense_results):
            c_id = chunk["id"]
            chunks_map[c_id] = chunk
            rrf_scores[c_id] = rrf_scores.get(c_id, 0.0) + (1.0 / (k + (rank + 1)))

        for rank, chunk in enumerate(bm25_results):
            c_id = chunk["id"]
            chunks_map[c_id] = chunk
            rrf_scores[c_id] = rrf_scores.get(c_id, 0.0) + (1.0 / (k + (rank + 1)))

        sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        return [chunks_map[cid] for cid in sorted_ids]

    def _execute_local_bm25(self, user_query: str, active_chunks: list) -> list:
        """Performs a tokenized keyword match across filtered database entries."""
        if not active_chunks:
            return []
        
        corpus = [chunk["text"].lower().split(" ") for chunk in active_chunks]
        bm25 = RankBM25Okapi(corpus)
        
        query_tokens = user_query.lower().split(" ")
        scores = bm25.get_scores(query_tokens)
        
        for idx, score in enumerate(scores):
            active_chunks[idx]["bm25_score"] = score
            
        sorted_chunks = sorted(active_chunks, key=lambda x: x.get("bm25_score", 0), reverse=True)
        return sorted_chunks[:15]

    def verify_and_retrieve(self, user_query: str, session_clearance: str = "L1", max_token_budget: int = 2000) -> list:
        """
        DYNAMIC TOKEN-LIMITED HYBRID RETRIEVAL:
        Preserves complete multi-tenant ABAC controls and structural layout parsing, 
        but dynamically packs the payload based on exact text token volume to protect HF Free-Tier APIs.
        """
        # --- GATE 1: PROMPT VERIFICATION INTENT INTERCEPTOR ---
        tickers, query_year, quarters, requests_internal = self._extract_dynamic_entities(user_query)
        
        effective_clearance = "L1"
        if session_clearance == "L2":
            effective_clearance = "L2"
        elif session_clearance == "L1" and requests_internal:
            print(" 🔐 [GUARDRAIL BLOCK] Input prompt rejected: L1 session requested restricted tracks.")
            return []

        where_clauses = [{"is_active": 1}]
        if tickers:
            where_clauses.append({"ticker": {"$in": tickers}} if len(tickers) > 1 else {"ticker": tickers[0]})
        if query_year:
            where_clauses.append({"year": str(query_year)})
        if quarters:
            where_clauses.append({"quarter": {"$in": quarters}} if len(quarters) > 1 else {"quarter": quarters[0]})
            
        if effective_clearance == "L1":
            where_clauses.append({"required_clearance": "L1"})
        else:
            where_clauses.append({"required_clearance": {"$in": ["L1", "L2"]}})

        compound_where = {"$and": where_clauses} if len(where_clauses) > 1 else where_clauses[0]

        # 1. RETRIEVE CANDIDATE CHUNKS VIA METADATA SLICE
        try:
            dense_raw = self.vector_db.collection.query(
                query_texts=[user_query],
                n_results=15,
                where=compound_where
            )
            all_matching_records = self.vector_db.collection.get(where=compound_where)
        except Exception as err:
            print(f" ⚠️  Database fetch dropped: {err}")
            return []

        if not dense_raw or not dense_raw['documents'] or not dense_raw['documents'][0]:
            return []

        dense_candidates = []
        for i in range(len(dense_raw['documents'][0])):
            dense_candidates.append({
                "id": dense_raw['ids'][0][i],
                "text": dense_raw['documents'][0][i],
                "meta": dense_raw['metadatas'][0][i]
            })

        all_candidates = []
        for i in range(len(all_matching_records['documents'])):
            all_candidates.append({
                "id": all_matching_records['ids'][i],
                "text": all_matching_records['documents'][i],
                "meta": all_matching_records['metadatas'][i]
            })

        # 2. RUN LEXICAL BM25 AND FUSE VIA RRF
        bm25_candidates = self._execute_local_bm25(user_query, all_candidates)
        fused_candidates = self._reciprocal_rank_fusion(dense_candidates, bm25_candidates, k=60)

        # 3. FIXED: NETWORKX LAYOUT CONTINUITY STITCHING LAYER
        # Re-build a mapping layout of text entries from our local candidate pool
        text_corpus_lookup = {item["id"]: item["text"] for item in all_candidates}
        
        for chunk in fused_candidates:
            current_id = chunk["id"]
            
            # Request all sibling chunks sharing the same parent container from NetworkX
            try:
                sibling_ids = self.graph_db.get_sequence_neighbors(current_id)
                if sibling_ids:
                    # Sort siblings based on their order number metadata to keep reading layout sequential
                    sibling_meta_pairs = []
                    for sid in sibling_ids:
                        if sid in text_corpus_lookup:
                            # Pull metadata directly out of your local candidate map
                            for cand in all_candidates:
                                if cand["id"] == sid:
                                    ord_num = int(cand["meta"].get("order_number", 0))
                                    sibling_meta_pairs.append((ord_num, text_corpus_lookup[sid]))
                                    break
                    
                    if sibling_meta_pairs:
                        sibling_meta_pairs.sort(key=lambda x: x[0])
                        ordered_texts = [text for _, text in sibling_meta_pairs]
                        # Merge the chunks back into a continuous, unbroken text canvas
                        chunk["text"] = "\n[Continuity Overlap Segment]...\n".join(ordered_texts)
            except Exception:
                pass

        # 4. CROSS-ENCODER RERANKING MATRIX
        pairs = [[user_query, chunk["text"]] for chunk in fused_candidates]
        if pairs:
            rerank_scores = self.reranker.predict(pairs)
            for idx, score in enumerate(rerank_scores):
                fused_candidates[idx]["rerank_score"] = float(score)
            
            fused_candidates = sorted(fused_candidates, key=lambda x: x.get("rerank_score", -99), reverse=True)

        # --- DYNAMIC TOKEN BUDGET PACKING LAYER ---
        verified_chunks = []
        current_token_count = 0

        for chunk in fused_candidates:
            # --- GATE 2: ANSWER LEAKAGE VERIFICATION ---
            chunk_clearance = chunk["meta"].get("required_clearance", "L1")
            if effective_clearance == "L1" and chunk_clearance == "L2":
                print(f" 🔐 [GUARDRAIL LEAK ALERT] Blocked an internal L2 block: {chunk['id']}")
                continue

            chunk_tokens = len(self.tokenizer.encode(chunk["text"]))
            
            if current_token_count + chunk_tokens <= max_token_budget:
                current_token_count += chunk_tokens
                verified_chunks.append(chunk)
            else:
                print(f" 🎯 [HF BUDGET SAFE] Context limit reached at {current_token_count} tokens. Truncated output payload.")
                break

        return verified_chunks