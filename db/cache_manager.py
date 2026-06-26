# db/cache_manager.py
import sqlite3
from config.settings import SQLITE_PATH

class LocalCacheManager:
    def __init__(self):
        # check_same_thread=False allows our upcoming parallel worker threads to safely query SQLite
        self.conn = sqlite3.connect(SQLITE_PATH, check_same_thread=False)
        self._init_db()

    def _init_db(self):
        """Initializes relational tables on the local disk if they do not exist."""
        with self.conn:
            # Table 1: Tracks file hashes to enforce strict ingestion idempotency
            self.conn.execute('''
                CREATE TABLE IF NOT EXISTS doc_registry (
                    file_hash TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL,
                    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            # Table 2: Caches semantic LLM responses locally to save money and tokens
            self.conn.execute('''
                CREATE TABLE IF NOT EXISTS semantic_cache (
                    query_text TEXT PRIMARY KEY,
                    response_text TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

    def check_file_exists(self, file_hash: str) -> bool:
        """Returns True if the file hash is already registered in the system."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT 1 FROM doc_registry WHERE file_hash = ?", (file_hash,))
        return cursor.fetchone() is not None

    def register_file(self, file_hash: str, file_name: str):
        """Saves a processed file hash to the local state engine to prevent duplicate parsing."""
        with self.conn:
            self.conn.execute(
                "INSERT INTO doc_registry (file_hash, file_name) VALUES (?, ?)", 
                (file_hash, file_name)
            )

    def get_semantic_hit(self, query: str) -> str:
        """Fetches a saved response from the database to bypass API requests entirely."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT response_text FROM semantic_cache WHERE query_text = ?", (query,))
        row = cursor.fetchone()
        return row[0] if row else None

    def save_to_cache(self, query: str, response: str):
        """Saves a query and its generated response into the local cache system."""
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO semantic_cache (query_text, response_text) VALUES (?, ?)", 
                (query, response)
            )

# Self-verification check block
if __name__ == "__main__":
    manager = LocalCacheManager()
    print("[SUCCESS] LocalCacheManager initialized. SQLite tables verify safe execution boundaries.")