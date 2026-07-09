# app.py  
import os
import time
import streamlit as st
from config import settings

# Database Backend Adapters
from db.cache_manager import LocalCacheManager
from db.chroma_store import LocalVectorStore
from db.graph import LocalGraphStore

# Core Production Engine Layers
from core.retrieval import AdvancedHybridRerankRetriever
from core.security import SecurityGuardrail
from core.llm_gateway import EnterpriseLLMGateway

# --- STREAMLIT PAGE CONFIGURATION ---
st.set_page_config(
    page_title="Enterprise GraphRAG Control Desk",
    page_icon="🛡️",
    layout="wide"
)

# Custom CSS for polished interface layout spacing
st.markdown("""
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 2rem;}
    .stMetric {background-color: #f8f9fa; padding: 10px; border-radius: 5px; border: 1px solid #e9ecef;}
    </style>
""", unsafe_with_html=True)

# --- DATABASE INFERENCE STORAGE CONFIGURATION ---
if "vector_db" not in st.session_state:
    try:
        st.session_state.cache_manager = LocalCacheManager()
        st.session_state.vector_db = LocalVectorStore()
        st.session_state.graph_db = LocalGraphStore()
        st.session_state.last_latency = 0.0
        st.session_state.retrieval_time = 0.0
    except Exception as err:
        st.error(f"🛑 Critical System Error: Failed to bind local storage layers: {err}")
        st.stop()

# --- SIDEBAR CONTROL PANEL Layout ---
st.sidebar.title("🔒 Security & Parameters")
st.sidebar.markdown("Manage system authorizations and execution boundaries in real-time.")

selected_clearance = st.sidebar.radio(
    "Session Clearance Token:", 
    options=["L1", "L2"], 
    index=0,
    key="user_clearance" 
)

# Clear Cache Option Utility aligned with the core/llm_gateway cache matrix
st.sidebar.markdown("---")
st.sidebar.subheader("🛠️ Cache Maintenance")
if st.sidebar.button("Wipe Semantic Query Cache", type="secondary"):
    try:
        # Connect directly to sqlite semantic cache engine to purge entries safely
        st.session_state.cache_manager.clear_semantic_cache()
        st.sidebar.success("Cache cleared cleanly!")
    except:
        st.sidebar.info("No active query caches exist.")

# --- INITIALIZE PRODUCTION WRAPPERS ---
# Direct bindings to your true core/ pipeline modules
guardrail = SecurityGuardrail()
retriever = AdvancedHybridRerankRetriever(
    vector_db=st.session_state.vector_db, 
    graph_db=st.session_state.graph_db
)
llm_gateway = EnterpriseLLMGateway()

# --- MAIN WORKSPACE RENDERER ---
st.title("📊 Autonomous Corporate Analytics Command Center")
st.markdown("Execute advanced Graph-Draped multi-ticker hybrid lookups across distributed tabular assets.")

user_query = st.text_input(
    "Analytical Query Input Box:",
    placeholder="e.g., compare operating metrics for aplle and microsoft for 2026"
)

col_run, col_status = st.columns([1, 4])
with col_run:
    execute_query = st.button("🚀 Analyze Datastores", type="primary", use_container_width=True)

if execute_query and user_query:
    diagnostic_container = st.container()
    
    try:
        # 1. GATE 1: INPUT SANITIZATION & PROMPT INJECTION SHIELD
        # Uses real regex rules to strip text breakers while preserving safe bracket syntax
        clean_query = guardrail.sanitize_input(user_query)
        
        # 2. STAGE 1: HYBRID VECTOR & GRAPH RETRIEVAL LOOP
        start_retrieval = time.time()
        with st.spinner("Executing hybrid retrieval matching matrix layers..."):
            retrieved_chunks = retriever.verify_and_retrieve(
                user_query=clean_query, 
                session_clearance=selected_clearance,
                max_token_budget=2200
            )
        st.session_state.retrieval_time = time.time() - start_retrieval
        
        # 3. GATE 2: POST-FILTER PAYLOAD COMPLIANCE MASKING
        # Double checks that no L2 text segments leak out into an L1 user session prompt
        masked_chunks = guardrail.enforce_data_masking(
            retrieved_chunks, 
            user_clearance=selected_clearance
        )
        
        if not masked_chunks:
            st.warning("⚠️ Access Barrier: Zero context nodes passed your current security clearance or chronological target bounds.")
        else:
            # 4. STAGE 2: INFERENCE AND SEMANTIC CACHE INTERCEPTION
            st.subheader("🤖 Streaming Synthesis (Qwen-2.5-72B-Instruct)")
            start_synthesis = time.time()
            
            # Delegates prompt construction, semantic cache tracking, and response streaming to gateway
            response_placeholder = st.empty()
            gathered_text = ""
            
            try:
                # Calls the synchronized core model pipeline function
                response_stream = llm_gateway.query_stream(
                    question=clean_query, 
                    context_chunks=masked_chunks, 
                    clearance=selected_clearance
                )
                
                # Check if it was an instant cache hit served as a plain string response
                if isinstance(response_stream, str):
                    gathered_text = response_stream
                    response_placeholder.markdown(gathered_text)
                    st.info("🎯 Cache Hit: Content loaded instantly from local storage ($0.00 Tokens Consumed)")
                else:
                    # Dynamically stream response tokens directly onto UI container workspace
                    for token in response_stream:
                        gathered_text += token
                        response_placeholder.markdown(gathered_text + "▌")
                    response_placeholder.markdown(gathered_text)
                    
                st.session_state.last_latency = time.time() - start_synthesis
                    
            except Exception as api_err:
                st.session_state.last_latency = time.time() - start_synthesis
                st.warning(f"⚠️ Inference Core Busy: API connection dropped or timed out. Direct retrievals remain complete.")
                st.info("Review highly verified data values inside the structured metric citation cards below.")
            
            # --- EVIDENCE RENDER ENGINE ---
            st.markdown("---")
            st.subheader("🏆 Surfaced Underlying Evidence Citations")
            
            for idx, chunk in enumerate(masked_chunks):
                meta = chunk.get('meta', {})
                doc_type = meta.get('type', 'digital_text')
                
                if doc_type == 'table' or "|" in chunk['text']:
                    badge = "📊 Structured Financial Table"
                elif doc_type == 'graph_relationship':
                    badge = "🔗 Knowledge Graph Relationship Node"
                else:
                    badge = "📝 Document Narrative Section"
                    
                with st.expander(f"📌 [Source #{idx+1}] {badge} | Filename: {meta.get('file_source')} | Target Asset: {meta.get('ticker')}"):
                    if "📊" in badge:
                        st.text(chunk['text']) # Monospaced text alignment for markdown matrix structures
                    else:
                        st.write(chunk['text']) # Fluid narrative rendering
                        
                    st.markdown(f"""
                    <div style="background-color:#f1f3f5; padding:8px; border-radius:4px; font-size:12px; color:#495057;">
                    <b>Context Blueprint Properties:</b> Fiscal Year: {meta.get('year')} &nbsp;|&nbsp; 
                    Page Location: {meta.get('page_number')} &nbsp;|&nbsp; 
                    Reporting Quarter: {meta.get('quarter')} &nbsp;|&nbsp; 
                    Security Access Boundary: {meta.get('required_clearance')}
                    </div>
                    """, unsafe_with_html=True)
                    
    except Exception as system_crash:
        # INTERACTIVE CRASH PANEL: Instantly reveals underlying logic errors on screen for trace tracking
        with diagnostic_container:
            st.error("🚨 Core Computational Processing Crash Detected")
            with st.expander("Expand Traceback Diagnostic Variables", expanded=True):
                st.code(f"Error Type: {type(system_crash).__name__}\nMessage: {str(system_crash)}")

# --- LIVE METRIC BENCHMARKS SIDEBAR ---
st.sidebar.markdown("---")
st.sidebar.subheader("⏱️ Telemetry Diagnostics")
st.sidebar.metric(label="Total Inference Overhead", value=f"{st.session_state.last_latency:.3f} sec")
st.sidebar.metric(label="Local Database Retrieval Lag", value=f"{st.session_state.retrieval_time:.3f} sec")

# # app.py 
# import requests
# import os
# import streamlit as st
# from config import settings
# from db.cache_manager import LocalCacheManager
# from db.chroma_store import LocalVectorStore
# from db.kuzu_graph import LocalGraphStore

# # --- FREE GENERATION API ENGINE + CACHE FUNCTION ---
# def generate_cached_answer(query_text, prompt_context, ticker):
#     """
#     Checks if a semantically similar query was already answered to save tokens.
#     If not, calls a free cloud inference LLM to generate a clean response.
#     """
#     # Create a simple, localized data directory cache structure
#     cache_dir = os.path.join(settings.DATA_DIR, ".query_cache")
#     os.makedirs(cache_dir, exist_ok=True)
    
#     # Simple semantic matching: Check for exact/near-exact question repeats locally
#     import hashlib
#     query_hash = hashlib.sha256(f"{ticker}_{query_text.strip().lower()}".encode()).hexdigest()
#     cache_path = os.path.join(cache_dir, f"{query_hash}.txt")
    
#     if os.path.exists(cache_path):
#         with open(cache_path, "r", encoding="utf-8") as f:
#             return f.read(), True # Cache Hit Indicator

#     # --- IF CACHE MISS: Hit the Free Inference Client Layer ---
#     # Using open-source Qwen-2.5-72B or Mistral models for heavy analytical reasoning
#     API_URL = "https://api-inference.huggingface.co/models/Qwen/Qwen2.5-72B-Instruct"
#     headers = {"Authorization": f"Bearer {os.getenv('HF_TOKEN', '')}"}
    
#     system_prompt = (
#         "You are an expert financial analyst. Answer the user's question using ONLY the provided verified context fragments. "
#         "If the answer cannot be confidently derived, state that explicitly. Be precise, short, and objective."
#     )
#     user_payload = f"Context Blocks:\n{prompt_context}\n\nQuestion: {query_text}\nAnswer:"
    
#     try:
#         # If your environment lacks an HF token, it defaults to public free-tier endpoints
#         response = requests.post(API_URL, headers=headers, json={
#             "inputs": f"<|system|>\n{system_prompt}\n<|user|>\n{user_payload}\n<|assistant|>",
#             "parameters": {"max_new_tokens": 400, "temperature": 0.1}
#         }, timeout=10)
        
#         raw_output = response.json()[0]['generated_text']
#         # Extract purely the model's new generation tokens cleanly
#         answer = raw_output.split("<|assistant|>")[-1].strip()
#     except Exception:
#         # Fallback if internet spikes or Hugging Face rate limits hit hard
#         answer = "⚠️ System Fallback: Retrieval complete. Check the Surfaced Citations below directly for verified values."

#     # Write back locally so the next recruiter gets an immediate $0.00 instantaneous load
#     with open(cache_path, "w", encoding="utf-8") as f:
#         f.write(answer)
        
#     return answer, False


# # --- MAIN WORKSPACE INTERFACE ---
# st.subheader(f"💬 Live Analytics Engine: {target_ticker}")
# user_query = st.text_input("Submit your analytical corporate query:", placeholder="e.g., Show me the operating income tables for 2026")

# if user_query:
#     try:
#         # 1. Pre-flight input guardrail scan
#         clean_query = guard.sanitize_input(user_query)
        
#         # 2. Hybrid Context Retrieval (Vector + BM25 + Graph Traversal)
#         with st.spinner("Executing concurrent lookups across diverse engines..."):
#             retrieved_chunks = retriever.retrieve_rich_context(
#                 user_query=clean_query,
#                 ticker=target_ticker,
#                 clearance=user_clearance
#             )
            
#         # 3. Post-retrieval context masking verification
#         secure_chunks = guard.enforce_data_masking(retrieved_chunks, user_clearance)
        
#         if not secure_chunks:
#             st.warning("Access Restriction or No Data Found: Context was blocked or filtered out based on your clearance tokens.")
#         else:
#             # Build unified string prompt block out of top-ranked secure assets
#             context_string = "\n\n".join([f"Source Page {c['meta']['page_number']}:\n{c['text']}" for c in secure_chunks[:4]])
            
#             # 4. Generate synthesized response using the Free Token Saving Cache Wrapper
#             with st.spinner("Analyzing text & graphs via Free Inference Core..."):
#                 final_answer, is_cached = generate_cached_answer(clean_query, context_string, target_ticker)
            
#             # Display generated summary response
#             if is_cached:
#                 st.info("🎯 Response loaded instantaneously from Local Semantic Query Cache ($0.00 Tokens Consumed)")
#             else:
#                 st.success("🤖 Generated Synthesis (Inference Core API Call)")
                
#             st.write(final_answer)
#             st.markdown("---")
            
#             # 5. Display verifiable underlying data proof points (Citations)
#             st.markdown(f"### 🏆 Underlying Evidence Citations for {target_ticker}")
#             for idx, chunk in enumerate(secure_chunks):
#                 meta = chunk.get('meta', {})
#                 title_prefix = "📊 Table Grid Block" if meta.get('type') == 'table' else "📝 Text Section"
                
#                 with st.expander(f"{title_prefix} #{idx+1} | Source: {meta.get('file_source')} | Page: {meta.get('page_number')}"):
#                     if meta.get('type') == 'table':
#                         st.text(chunk['text'])  # Keeps tabular grid alignment pristine
#                     else:
#                         st.write(chunk['text'])
#                     st.caption(f"**Metadata Profile:** Asset: {meta.get('ticker')} | Year: {meta.get('year')} | Clearance Required: {meta.get('required_clearance')}")
                    
#     except PermissionError as security_error:
#         st.error(f"🛑 Security Exception Intercept: {security_error}")