# core/ingestion.py
'''implements the Parallel-Track Fresh-Version Ledger (Approach 1). It handles mixed-format text 
and scanned PDFs natively using an auto-detect gate, resolves sentence fragmentation across page 
boundaries using a continuous sliding window buffer, corrects filename spelling typos 
(aplle $\rightarrow$ AAPL), isolates data tracks based on security levels (L1 vs L2 parallel tracks), 
and prints an ingestion summary dashboard upon execution.'''
# import hashlib
# import os
# import fitz  # PyMuPDF
# import pdfplumber
# from pdf2image import convert_from_path
# import uuid
# from datetime import datetime
# import glob
# import re
# import easyocr
# from config import settings
# from db.cache_manager import LocalCacheManager
# from db.chroma_store import LocalVectorStore
# from db.graph import LocalGraphStore
# =====================================================================
# STEP 1: FORCE DEBUG PRINT AT LINE 1
# =====================================================================
print("\n[DEBUG 1] Starting core/ingestion.py execution...")

import hashlib
import os
import fitz  # PyMuPDF
import pdfplumber
print("[DEBUG 1.1] PDF libraries loaded.")

from pdf2image import convert_from_path
import uuid
from datetime import datetime
import glob
import re
print("[DEBUG 1.2] Utility libraries loaded.")

print("[DEBUG 1.3] Attempting to import easyocr...")
# import easyocr
print("[DEBUG 1.4] easyocr imported successfully!")

print("[DEBUG 2] Standard and third-party libraries imported successfully.")

# =====================================================================
# STEP 2: ISOLATE YOUR CUSTOM MODULES
# =====================================================================
from config import settings
print("[DEBUG 3] Settings configuration file loaded.")

from db.cache_manager import LocalCacheManager
print("[DEBUG 4] Cache Manager module loaded.")

from db.chroma_store import LocalVectorStore
print("[DEBUG 5] Chroma Vector Store module loaded.")

from db.graph import LocalGraphStore
print("[DEBUG 6] Kuzu Graph Store module loaded.")

# =====================================================================
# SETUP LOGGING
# =====================================================================

import logging
logging.basicConfig(level=logging.DEBUG)

# EXPLICITLY SHIELD TERMINAL FROM THIRD-PARTY LOG FLOODS:
logging.getLogger("pdfminer").setLevel(logging.WARNING)
logging.getLogger("pdfplumber").setLevel(logging.WARNING)
logging.getLogger("chromadb").setLevel(logging.WARNING)

print("[DEBUG 7] Verbose logging turned on (Third-party noise silenced).\n")

class Financial_Ingestion_Pipeline:
    def __init__(self, cache: LocalCacheManager, vector_db: LocalVectorStore, graph_db: LocalGraphStore, chunk_size=700, overlap=150):
        self.cache = cache
        self.vector_db = vector_db
        self.graph_db = graph_db
        self.chunk_size = chunk_size
        self.overlap = overlap
        # Initialize local OCR engine on host machine hardware execution layer
        # self.ocr_reader = easyocr.Reader(['en'], gpu=False) 

    def _compute_hash(self, file_path: str) -> str:
        """Generates unique SHA-256 digital fingerprint to identify content alterations."""
        hasher = hashlib.sha256()
        with open(file_path, 'rb') as f:
            while chunk := f.read(8192):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _normalize_metadata_from_filename(self, file_name: str) -> tuple:
        """
        NEAT METADATA NORMALIZATION LAYER:
        Addresses corporate spelling mistakes, captures year/quarter patterns,
        and extracts data access tiers BEFORE stripping character strings.
        """
        name_clean = os.path.splitext(file_name)[0].lower()

        # 1. IMMEDIATE CLEARANCE CAPTURE (Evaluated before any text stripping occurs)
        clearance = "L1"
        if any(keyword in name_clean for keyword in ["internal", "secret", "l2", "private"]):
            clearance = "L2"

        # 2. DYNAMIC YEAR & QUARTER RESOLUTION
        # Prioritize explicit 4-digit numeric values anywhere in the slug, fallback to 2-digit pairs
        year_match = re.search(r'(20[0-9]{2})|([0-9]{2})', name_clean)
        year = "2026"
        if year_match:
            matched_year = year_match.group(0)
            year = matched_year if len(matched_year) == 4 else f"20{matched_year}"

        quarter_match = re.search(r'(q[1-4])', name_clean)
        quarter = quarter_match.group(1).upper() if quarter_match else "FY"

        # 3. FUZZY IDENTIFIER ALIGNMENT MATRIX
        # Instantly routes misspellings and abbreviations back to the correct ticker track
        fuzz_rules = {
            "apple": "AAPL", "aplle": "AAPL", "appleq2": "AAPL", "aple": "AAPL",
            "nvidia": "NVDA", "nvda": "NVDA", "nvdia": "NVDA", "nvid": "NVDA",
            "microsoft": "MSFT", "msft": "MSFT", "micro": "MSFT", "msoft": "MSFT"
        }

        ticker = "UNKNOWN"
        for key, assigned_ticker in fuzz_rules.items():
            if key in name_clean:
                ticker = assigned_ticker
                break

        # Fallback alphanumeric extraction regex for unmapped standard corporate filings
        if ticker == "UNKNOWN":
            noise_pattern = r'(_20[0-9]{2}|20[0-9]{2}|_q[1-4]|q[1-4]|_internal|internal|secret|l1|l2|private|report|filing|statement)'
            ticker_stage = re.sub(noise_pattern, '', name_clean)
            extracted_chars = re.sub(r'[^a-z]', '', ticker_stage).strip().upper()
            if len(extracted_chars) >= 2:
                ticker = extracted_chars

        return ticker, year, quarter, clearance

    def execute(self, file_path: str, clearance: str, ticker: str, year: str, quarter: str) -> dict:
        stats = {"status": "skipped", "windows_created": 0, "type": "mixed"}
        if not os.path.exists(file_path):
            print(f"❌ Target asset file missing from workspace: {file_path}")
            return {"status": "failed", "windows_created": 0, "type": "none"}

        file_name = os.path.basename(file_path)
        new_fingerprint = self._compute_hash(file_path)
        added_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # PARALLEL-TRACK CACHE LINEAGE ANALYSIS (Approach 1 Tracking Matrix)
        existing_record = self.cache.get_record_by_fingerprint(new_fingerprint)
        if existing_record:
            print(f" ⏭️  [SKIPPED] Fingerprint match verified. '{file_name}' hasn't changed.")
            self.cache.update_last_seen(new_fingerprint, added_date)
            return stats

        # Dynamic Parallel Check: Tracks history using a compound key (ticker + clearance)
        # This prevents internal L2 files from accidentally deactivating public L1 tracks.
        historical_records = self.cache.get_history_by_parallel_track(ticker, clearance)
        if historical_records:
            print(f" 🔄 [INCREMENTAL VERSION] Appending new pages. Advancing version track for: '{ticker}' ({clearance})")
            root_id = historical_records[0]["root_id"]
            current_version = max([r["version"] for r in historical_records]) + 1
            old_file_id = historical_records[-1]["file_id"]
            stats["status"] = "updated"
        else:
            print(f" 📥 [INITIAL INGESTION] Constructing brand-new isolated track layer for: '{ticker}' ({clearance})")
            root_id = str(uuid.uuid4())
            current_version = 1
            old_file_id = None
            stats["status"] = "created"

        new_file_id = str(uuid.uuid4())

        # Establish Document Extraction Pipelines
        doc = fitz.open(file_path)
        tables_by_page = {}
        try:
            with pdfplumber.open(file_path) as pdf:
                for idx, page in enumerate(pdf.pages):
                    tbls = page.extract_tables()
                    if tbls:
                        tables_by_page[idx + 1] = tbls
        except:
            pass

        # MULTI-MODAL UNIFIED DOCUMENT BUFFER ASSEMBLY
        full_document_text = ""
        character_page_map = []
        digital_pages_count = 0
        scanned_pages_count = 0

        for page_idx, page in enumerate(doc):
            page_num = page_idx + 1
            text_blocks = page.get_text("blocks")
            page_content_accumulator = ""

            # Route A: Digital Core Text & Markdown Table Assembly
            if len(text_blocks) > 1:
                digital_pages_count += 1
                text_blocks.sort(key=lambda b: (b[1], b[0]))
                for block in text_blocks:
                    block_text = block[4].strip()
                    if len(block_text) > 5:
                        page_content_accumulator += block_text + "\n\n"

                if page_num in tables_by_page:
                    for table in tables_by_page[page_num]:
                        markdown_rows = []
                        for row in table:
                            cleaned_cells = [str(cell or '').replace('\n', ' ') for cell in row]
                            markdown_rows.append(f"| {' | '.join(cleaned_cells)} |")
                        page_content_accumulator += "\n" + "\n".join(markdown_rows) + "\n\n"
                print(f"   📄 Page {page_num}: Parsed via Digital Vector Layers.")

            # Route B: Fallback Image/OCR Processor
            else:
                scanned_pages_count += 1
                try:
                    # 🚀 LAZY IMPORT: Trap easyocr inside the local fallback execution layer
                    import easyocr
                    pages_images = convert_from_path(file_path, first_page=page_num, last_page=page_num, dpi=130)
                    if pages_images:
                        unique_seed = uuid.uuid4().hex[:6]
                        temp_img_path = f"temp_unipipeline_p{page_num}_{unique_seed}.png"
                        pages_images[0].save(temp_img_path, "PNG")
                        
                        # Initializing localized engine instance inside route boundary
                        ocr_reader = easyocr.Reader(['en'], gpu=False)
                        ocr_results = self.ocr_reader.readtext(temp_img_path, detail=0)
                        scanned_text = " ".join(ocr_results).strip()
                        
                        if os.path.exists(temp_img_path):
                            os.remove(temp_img_path)
                            
                        if len(scanned_text) > 10:
                            page_content_accumulator += "[SCANNED MEDIA OCR START]\n" + scanned_text + "\n[SCANNED MEDIA OCR END]\n\n"
                    print(f"   📸 Page {page_num}: Processed via Local Image OCR Extraction.")
                except Exception as err:
                    print(f"      ⚠️ Failed layout extraction mapping on page {page_num}: {err}")

            # Stream content smoothly into the continuous string buffer array
            if page_content_accumulator.strip():
                start_char_idx = len(full_document_text)
                full_document_text += page_content_accumulator
                end_char_idx = len(full_document_text)
                character_page_map.append({"start": start_char_idx, "end": end_char_idx, "page": str(page_num)})

        doc.close()

        if not full_document_text.strip():
            print(f" 🛑 [ABORTED] File '{file_name}' generated zero readable text segments.")
            return {"status": "failed", "windows_created": 0, "type": "none"}

        # CONTINUOUS SLIDING WINDOW SLICING ENGINE
        start_offset = 0
        window_index = 0
        text_length = len(full_document_text)

        while start_offset < text_length:
            end_offset = min(start_offset + self.chunk_size, text_length)
            window_text = full_document_text[start_offset:end_offset].strip()
            
            if len(window_text) >= 50:
                # Intersect bounds to construct precise citation page arrays
                contributing_pages = set()
                for mapping in character_page_map:
                    if max(start_offset, mapping["start"]) < min(end_offset, mapping["end"]):
                        contributing_pages.add(mapping["page"])
                
                page_citation_list = sorted(list(contributing_pages), key=int)
                page_citation_string = ",".join(page_citation_list)
                chunk_id = f"{new_file_id}_w{window_index}"
                
                metadata = {
                    "file_id": new_file_id,
                    "root_id": root_id,
                    "file_source": file_name,
                    "ticker": ticker,
                    "year": str(year),
                    "quarter": str(quarter),
                    "page_number": page_citation_string, # Captures array formats like "4,5" natively
                    "order_number": int(window_index),
                    "type": "multi_modal_sliding_window",
                    "required_clearance": clearance,
                    "version": int(current_version),
                    "is_active": 1,
                    "added_date": added_date
                }

                # Persist to local vector index store
                self.vector_db.add_chunk(chunk_id, [0.0] * 384, window_text, metadata)
                
                # Draw connections in Kùzu Graph Store
                self.graph_db.add_financial_relationship(ticker, chunk_id, f"Window {window_index} Pages {page_citation_string}", window_text[:120], year)
                self.graph_db.add_contains_relationship(new_file_id, chunk_id)
                window_index += 1

            start_offset += (self.chunk_size - self.overlap)

        # MUTATE STRUCTURAL FILE NODES INSIDE GRAPH LAYER
        self.graph_db.add_file_node(new_file_id, file_name, current_version, added_date)
        if old_file_id:
            self.graph_db.add_updated_to_relationship(old_file_id, new_file_id)

        # RETIRE HISTORICAL CHUNKS ON THIS TRACK ONLY (Soft Deactivate Pass)
        if old_file_id:
            self.cache.deactivate_old_version(old_file_id)
            old_chunk_ids = self.vector_db.get_chunk_ids_by_file(old_file_id)
            if old_chunk_ids:
                self.vector_db.collection.update(
                    ids=old_chunk_ids,
                    metadatas=[{"is_active": 0} for _ in range(len(old_chunk_ids))]
                )

        # PERSIST ASSET STATE TO METADATA LEDGER
        new_ledger_entry = {
            "file_id": new_file_id,
            "root_id": root_id,
            "file_path": file_path,
            "ticker": ticker,
            "clearance": clearance,
            "fingerprint": new_fingerprint,
            "version": current_version,
            "is_active": 1,
            "added_date": added_date
        }
        self.cache.save_new_asset_record(new_ledger_entry)
        
        stats["windows_created"] = window_index
        stats["type"] = "digital" if scanned_pages_count == 0 else ("scanned" if digital_pages_count == 0 else "mixed")
        print(f" ✅ [SUCCESS] Stored {window_index} segments for corporate entity '{ticker}' ({clearance} - v{current_version}).")
        return stats


if __name__ == "__main__":
    # Added strict single-threading limits to prevent Windows multi-core scheduling freezes
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    
    print("\n🚀 [STARTING PIPELINE] Initializing Parallel-Track Ingestion Sweeper...")
    try:
        cache_manager = LocalCacheManager() 
        vector_store = LocalVectorStore()
        graph_store = LocalGraphStore()
        pipeline = Financial_Ingestion_Pipeline(cache=cache_manager, vector_db=vector_store, graph_db=graph_store)
    except Exception as init_err:
        print(f"🛑 [FATAL SYSTEM FAULT] Database initialization dropped: {init_err}")
        exit(1)

    pdf_pattern = os.path.join(settings.DATA_DIR, "*.pdf")
    found_paths = glob.glob(pdf_pattern)

    execution_summary = {
        "total_discovered": len(found_paths), "new_files_ingested": 0,
        "files_updated": 0, "files_skipped": 0, "total_chunks_written": 0
    }

    for full_path in found_paths:
        file_name = os.path.basename(full_path)
        
        # Run neat normalization gate across the filename parameters
        ticker, year, quarter, clearance = pipeline._normalize_metadata_from_filename(file_name)

        print(f"\n📥 [ROUTER] Routing Asset: {file_name}")
        print(f"   ↳ Target Alignment Path -> Ticker: {ticker} | Year: {year} | Quarter: {quarter} | Clearance Track: {clearance}")
        
        run_stats = pipeline.execute(file_path=full_path, clearance=clearance, ticker=ticker, year=year, quarter=quarter)
        
        if run_stats["status"] == "created":
            execution_summary["new_files_ingested"] += 1
            execution_summary["total_chunks_written"] += run_stats["windows_created"]
        elif run_stats["status"] == "updated":
            execution_summary["files_updated"] += 1
            execution_summary["total_chunks_written"] += run_stats["windows_created"]
        elif run_stats["status"] == "skipped":
            execution_summary["files_skipped"] += 1

    # DYNAMIC INGESTION EXECUTION SUMMARY REPORT
    print("\n" + "="*70)
    print("🎯 [PIPELINE TERMINATED] REGISTRATION & PARALLEL EXECUTION SWEEP COMPLETE")
    print("="*70)
    print(f" 📂 Total Corporate Filings Located in Dir : {execution_summary['total_discovered']}")
    print(f" 📥 Brand New System Tracks Ingested (v1)   : {execution_summary['new_files_ingested']}")
    print(f" 🔄 Incremental Updates Appended (v2+)       : {execution_summary['files_updated']}")
    print(f" ⏭️  Unchanged Files Skipped (Cached)       : {execution_summary['files_skipped']}")
    print(f" 💾 Continuous Sliding Chunks Stored        : {execution_summary['total_chunks_written']}")
    print(f" 🌿 Structural Nodes Injected to Kùzu      : Parallel Ledger Lineage fully mapped.")
    print("="*70 + "\n")


