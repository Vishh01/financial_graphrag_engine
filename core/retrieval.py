# core/retrieval.py
from db.chroma_store import LocalVectorStore
from db.kuzu_graph import LocalGraphStore

class KnowledgeFusionRetriever:
    def __init__(self, vector_db: LocalVectorStore, graph_db: LocalGraphStore):
        self.vector_db = vector_db
        self.graph_db = graph_db

    def _mock_query_vector(self) -> list:
        """Returns a matching 384-dimension blank array for offline tracking."""
        return [0.0] * 384

    def compile_fused_context(self, user_query: str, ticker: str, user_clearance: str) -> str:
        """Pulls facts from both vector and graph layers, merging them into one context block."""
        
        # 1. Fetch from Vector Layer (Enforcing strict database-level ABAC)
        mock_vec = self._mock_query_vector()
        vector_chunks = self.vector_db.query_with_abac(
            query_vector=mock_vec, 
            max_results=2, 
            clearance_level=user_clearance
        )
        
        # 2. Fetch from Graph Layer (Pulling structural connections natively via Cypher)
        graph_facts = []
        try:
            query = """
                MATCH (c:Company {name: $ticker})-[:RELATED_TO]->(m:FinancialMetric)
                RETURN m.title, m.value
            """
            response = self.graph_db.conn.execute(query, {"ticker": ticker})
            while response.has_next():
                row = response.get_next()
                graph_facts.append(f"Structured Fact: {ticker} -> {row[0]}: {row[1]}")
        except Exception as e:
            graph_facts.append(f"No graph relationships structurally indexed for {ticker}.")

        # 3. Fuse the layers together
        fused_context = "=== UNIFIED CONTEXT POOL ===\n"
        fused_context += "--- Semantic Text Chunks (Vector Store) ---\n"
        for chunk in vector_chunks:
            fused_context += f"- {chunk}\n"
            
        fused_context += "\n--- Structural Relationships (Graph Store) ---\n"
        for fact in graph_facts:
            fused_context += f"- {fact}\n"
            
        return fused_context

# Self-verification block to execute and test retrieval routing offline
if __name__ == "__main__":
    v_store = LocalVectorStore()
    g_store = LocalGraphStore()
    retriever = KnowledgeFusionRetriever(v_store, g_store)
    
    print("\n--- TESTING SECURITY CLEARANCE: LEVEL L2 ---")
    context_l2 = retriever.compile_fused_context("What are the assets?", ticker="AAPL", user_clearance="L2")
    print(context_l2)

    print("\n--- TESTING SECURITY LOCKOUT: LEVEL L1 (Should return no vector chunks) ---")
    context_l1 = retriever.compile_fused_context("What are the assets?", ticker="AAPL", user_clearance="L1")
    print(context_l1)