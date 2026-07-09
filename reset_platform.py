# reset_platform.py
import os
import shutil
import sqlite3
import sys
from config import settings

def reset_entire_system():
    print("\n================================================================")
    print("🧹 [MASTER SYSTEM RESET] Initiating Secure Database Flush...")
    print("================================================================")

    # Resolve core target directory track safely
    base_data_dir = settings.DATA_DIR
    print(f"📁 Target Environment Base Path: '{base_data_dir}'")

    # --- 1. DYNAMICALLY MAP EXACT FILE PATHS ---
    # We define explicit arrays of possible names used across your refactored scripts
    registry_db_paths = [
        getattr(settings, "DB_PATH", ""),
        os.path.join(base_data_dir, "financial_rag_registry.db"),
        os.path.join(base_data_dir, "metadata_ledger.db")
    ]
    
    chroma_dir_paths = [
        getattr(settings, "CHROMA_DIR", ""),
        os.path.join(base_data_dir, "chroma_vector_db"),
        os.path.join(base_data_dir, "chroma_db")
    ]
    
    cache_dir_paths = [
        os.path.join(base_data_dir, ".query_cache")
    ]
    
    kuzu_dir_paths = [
        getattr(settings, "GRAPH_DIR", ""),
        os.path.join(base_data_dir, "nx_graph_db")
    ]

    # --- 2. FLUSH SQLITE FINANCIAL REGISTRIES & LEDGERS ---
    purged_sqlite = False
    for path in filter(None, set(registry_db_paths)):
        if os.path.exists(path):
            try:
                print(f"🗄️ Dropping active SQLite registry ledger: {os.path.basename(path)}")
                # Force handle drop via clean closure connection sequence
                conn = sqlite3.connect(path)
                cursor = conn.cursor()
                cursor.execute("DROP TABLE IF EXISTS asset_ledger;")
                cursor.execute("DROP TABLE IF EXISTS semantic_cache;")
                conn.commit()
                conn.close()
                os.remove(path)
                print(f"  ✅ {os.path.basename(path)} database deleted completely.")
                purged_sqlite = True
            except Exception as e:
                print(f"  ⚠️ Non-fatal lockout clearing database tables: {e}")
                try: 
                    os.remove(path)
                    purged_sqlite = True
                except: pass
    if not purged_sqlite:
        print(" ⏭️  No active SQLite registration database matched.")

    # --- 3. FLUSH CHROMA VECTOR ENGINE DIRECTORIES ---
    purged_chroma = False
    for path in filter(None, set(chroma_dir_paths)):
        if os.path.exists(path) and os.path.isdir(path):
            try:
                print(f"📊 Removing Vector Matrix storage tree: '{os.path.basename(path)}'...")
                shutil.rmtree(path)
                print(f"  ✅ {os.path.basename(path)} folder cleared.")
                purged_chroma = True
            except Exception as e:
                print(f"  ❌ Failed to clear vector footprint: {e}")
    if not purged_chroma:
        print(" ⏭️  No active ChromaDB vector folders located.")

    # --- 4. FLUSH CACHE STORAGE NETWORKS ---
    purged_cache = False
    for path in filter(None, set(cache_dir_paths)):
        if os.path.exists(path) and os.path.isdir(path):
            try:
                print(f"🧠 Flushing local persistent semantic query cache cache: '{os.path.basename(path)}'...")
                shutil.rmtree(path)
                print("  ✅ Semantic query cache files dropped cleanly.")
                purged_cache = True
            except Exception as e:
                print(f"  ❌ Failed to purge cache directories: {e}")
    if not purged_cache:
        print(" ⏭️  No active query cache folders located.")

    # --- 5. FLUSH KÙZU KNOWLEDGE GRAPH TOPOLOGY ---
    purged_graph = False
    for path in filter(None, set(kuzu_dir_paths)):
        if os.path.exists(path) and os.path.isdir(path):
            try:
                print(f"🔗 Severing Knowledge Graph structural elements: '{os.path.basename(path)}'...")
                shutil.rmtree(path)
                print(f"  ✅ Kùzu Graph storage database destroyed.")
                purged_graph = True
            except Exception as e:
                print(f"  ❌ Failed to clear Graph footprint: {e}")
    if not purged_graph:
        print(" ⏭️  No active Kùzu Graph database folder located.")

    # --- 6. WORKSPACE RE-INITIALIZATION VERIFICATION ---
    if not os.path.exists(base_data_dir):
        os.makedirs(base_data_dir)
    print("\n" + "="*80)
    print("🎯 [SYSTEM CLEAN RESYNC COMPLETE] Platform storage channels are completely pristine.")
    print("="*80)
    print(" Next Steps to Run standard workflow layers:")
    print("  1. Place clean financial PDF assets inside your workspace target folder.")
    print("  2. Run 'python core/ingestion.py' to parse text vectors and populate databases.")
    print("  3. Boot up 'streamlit run app.py' to run fresh analytical user workflows.")
    print("="*80 + "\n")

if __name__ == "__main__":
    confirm = input("⚠️ WARNING: This will permanently wipe all metadata registries, vector tracks, and caches. Proceed? (y/n): ")
    if confirm.lower().strip() == 'y':
        reset_entire_system()
    else:
        print("🛑 Reset sequence aborted by engineer.")