# db/cache_manager.py
import sqlite3
import json
from config.settings import SQLITE_PATH

class LocalCacheManager:
    """
    Relational State & Ledger Database Engine.
    Handles Approach 1 Multi-Tenant Document Versioning for ingestion,
    and isolates Semantic Cache streams using ABAC + Entity boundaries.
    """
    def __init__(self):
        # check_same_thread=False allows background workers to concurrently update state safely
        self.conn = sqlite3.connect(SQLITE_PATH, check_same_thread=False)
        self._init_db()

    def _init_db(self):
        """Initializes high-precision relational ledger tables on the local disk if missing."""
        with self.conn:
            # Table 1: Approach 1 Parallel-Track Fresh-Version Asset Ledger
            # Fully supports everything core/ingestion.py requires out of the box
            self.conn.execute('''
                CREATE TABLE IF NOT EXISTS asset_ledger (
                    file_id TEXT PRIMARY KEY,
                    root_id TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    clearance TEXT NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    version INTEGER NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    added_date TIMESTAMP NOT NULL
                )
            ''')
            
            # Table 2: Security-Isolated, Metadata-Gated Semantic Cache Registry
            # Blocks L1 users from viewing L2 cached data and shields against company data collision
            self.conn.execute('''
                CREATE TABLE IF NOT EXISTS secure_semantic_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_text TEXT NOT NULL UNIQUE,
                    tickers TEXT NOT NULL,      -- Stored as JSON serialized array string
                    quarters TEXT NOT NULL,     -- Stored as JSON serialized array string
                    year TEXT NOT NULL,
                    cached_clearance TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

    # =====================================================================
    # INGESTION PIPELINE ALIGNMENT HOOKS (Ensures core/ingestion.py functions)
    # =====================================================================

    def get_record_by_fingerprint(self, fingerprint: str) -> dict | None:
        """Checks if a document file fingerprint already exists to guarantee ingestion idempotency."""
        self.conn.row_factory = sqlite3.Row
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM asset_ledger WHERE fingerprint = ?", (fingerprint,))
        row = cursor.fetchone()
        return dict(row) if row else None

    def update_last_seen(self, fingerprint: str, date_str: str) -> None:
        """Updates timestamp or logging markers on unchanged duplicate files during sweeps."""
        with self.conn:
            self.conn.execute(
                "UPDATE asset_ledger SET added_date = ? WHERE fingerprint = ?",
                (date_str, fingerprint)
            )

    def get_history_by_parallel_track(self, ticker: str, clearance: str) -> list:
        """Retrieves history grouped by compound isolation keys (Ticker + Clearance Track)."""
        self.conn.row_factory = sqlite3.Row
        cursor = self.conn.cursor()
        # Sort ascending by version so the pipeline can always compute max([r['version']]) smoothly
        cursor.execute(
            "SELECT * FROM asset_ledger WHERE ticker = ? AND clearance = ? ORDER BY version ASC",
            (ticker, clearance)
        )
        return [dict(row) for row in cursor.fetchall()]

    def deactivate_old_version(self, old_file_id: str) -> None:
        """Soft-deactivates historical version index tracks within the local file registry database."""
        with self.conn:
            self.conn.execute(
                "UPDATE asset_ledger SET is_active = 0 WHERE file_id = ?",
                (old_file_id,)
            )

    def save_new_asset_record(self, record_dict: dict) -> None:
        """Commits an entirely new multi-tenant report registration row directly to the asset registry ledger."""
        with sqlite3.connect(SQLITE_PATH) as sync_conn:  # Direct isolation transaction context
            sync_conn.execute("""
                INSERT INTO asset_ledger 
                (file_id, root_id, file_path, ticker, clearance, fingerprint, version, is_active, added_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record_dict["file_id"],
                record_dict["root_id"],
                record_dict["file_path"],
                record_dict["ticker"],
                record_dict["clearance"],
                record_dict["fingerprint"],
                int(record_dict["version"]),
                int(record_dict["is_active"]),
                record_dict["added_date"]
            ))

    # =====================================================================
    # STREAMLIT PERSISTENT BACKEND CACHE HOOKS (Ensures cost stability)
    # =====================================================================

    def load_all_cached_records(self) -> list:
        """Pre-loads all persistent secure cache strings into application memory at frontend bootup."""
        self.conn.row_factory = sqlite3.Row
        cursor = self.conn.cursor()
        cursor.execute("SELECT query_text, tickers, quarters, year, cached_clearance, response_text FROM secure_semantic_cache")
        rows = cursor.fetchall()
        
        loaded_cache = []
        for row in rows:
            loaded_cache.append({
                "query": row["query_text"],
                "tickers": json.loads(row["tickers"]),
                "quarters": json.loads(row["quarters"]),
                "year": row["year"],
                "cached_clearance": row["cached_clearance"],
                "response": row["response_text"]
            })
        return loaded_cache

    def persist_new_cache_entry(self, query_text: str, tickers: list, quarters: list, year: str, session_clearance: str, response_text: str):
        """Permanently saves a token-expensive generation answer payload to disk storage."""
        with self.conn:
            try:
                self.conn.execute("""
                    INSERT OR REPLACE INTO secure_semantic_cache 
                    (query_text, tickers, quarters, year, cached_clearance, response_text)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    query_text, 
                    json.dumps(tickers), 
                    json.dumps(quarters), 
                    year, 
                    session_clearance, 
                    response_text
                ))
            except sqlite3.Error as e:
                print(f" ⚠️ [DB CACHE WRITER WARNING] SQLite disk drop: {e}")

# Self-verification check block
if __name__ == "__main__":
    manager = LocalCacheManager()
    print("[SUCCESS] LocalCacheManager initialized seamlessly. Both Ingestion Ledger and Secure Cache tables map successfully.")


# # db/cache_manager.py
# import sqlite3
# from config.settings import SQLITE_PATH

# class LocalCacheManager:
#     def __init__(self):
#         # check_same_thread=False allows parallel worker threads to safely query SQLite
#         self.conn = sqlite3.connect(SQLITE_PATH, check_same_thread=False)
#         self._init_db()

#     def _init_db(self):
#         """Initializes relational tables on the local disk if they do not exist."""
#         with self.conn:
#             # Table 1: Tracks file hashes to enforce strict ingestion idempotency
#             self.conn.execute('''
#                 CREATE TABLE IF NOT EXISTS doc_registry (
#                     file_hash TEXT PRIMARY KEY,
#                     file_name TEXT NOT NULL,
#                     ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#                 )
#             ''')
#             # Table 2: Caches semantic LLM responses locally to save money and tokens
#             self.conn.execute('''
#                 CREATE TABLE IF NOT EXISTS semantic_cache (
#                     query_text TEXT PRIMARY KEY,
#                     response_text TEXT NOT NULL,
#                     timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
#                 )
#             ''')

#     def check_file_exists(self, file_hash: str) -> bool:
#         """Returns True if the file hash is already registered in the system."""
#         cursor = self.conn.cursor()
#         cursor.execute("SELECT 1 FROM doc_registry WHERE file_hash = ?", (file_hash,))
#         return cursor.fetchone() is not None

#     def register_file(self, file_hash: str, file_name: str):
#         """Saves a processed file hash to the local state engine to prevent duplicate parsing."""
#         with self.conn:
#             # OPTIMIZATION: INSERT OR IGNORE avoids throwing IntegrityErrors on subsequent scans
#             self.conn.execute(
#                 "INSERT OR IGNORE INTO doc_registry (file_hash, file_name) VALUES (?, ?)", 
#                 (file_hash, file_name)
#             )

#     def get_semantic_hit(self, query: str) -> str:
#         """Fetches a saved response from the database to bypass API requests entirely."""
#         cursor = self.conn.cursor()
#         cursor.execute("SELECT response_text FROM semantic_cache WHERE query_text = ?", (query,))
#         row = cursor.fetchone()
#         return row[0] if row else None

#     def save_to_cache(self, query: str, response: str):
#         """Saves a query and its generated response into the local cache system."""
#         with self.conn:
#             self.conn.execute(
#                 "INSERT OR IGNORE INTO semantic_cache (query_text, response_text) VALUES (?, ?)", 
#                 (query, response)
#             )

# # Self-verification check block
# if __name__ == "__main__":
#     manager = LocalCacheManager()
#     print("[SUCCESS] LocalCacheManager initialized. SQLite tables verify safe execution boundaries.")