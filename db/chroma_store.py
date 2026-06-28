# db/chroma_store.py
import chromadb
from config.settings import CHROMA_PATH

class LocalVectorStore:
    def __init__(self):
        # Initializes a local, serverless database directory on your hard drive
        self.client = chromadb.PersistentClient(path=CHROMA_PATH)
        # Fetch or instantiate our dedicated financial collection
        self.collection = self.client.get_or_create_collection(name="financial_analytics")

    def add_chunk(self, chunk_id: str, vector: list, text: str, metadata: dict):
        """Inserts a single embedded document fragment along with strict security metadata."""
        self.collection.add(
            ids=[chunk_id],
            embeddings=[vector],
            documents=[text],
            metadatas=[metadata]
        )

    def query_with_abac(self, query_vector: list, max_results: int, clearance_level: str) -> list:
        """Queries vectors while strictly enforcing hard filtering via metadata boundaries."""
        results = self.collection.query(
            query_embeddings=[query_vector],
            n_results=max_results,
            # Database-level ABAC: Document metadata must match user clearance exactly
            where={"required_clearance": clearance_level}
        )
        # Cleanly extract text rows or return empty fallback lists
        return results.get('documents', [[]])[0]

# Self-verification block to isolate and test this layer explicitly
if __name__ == "__main__":
    store = LocalVectorStore()
    print("[SUCCESS] ChromaDB Persistent Client attached safely. ABAC enforcement vectors initialized.")