# config/settings.py
import os
from pathlib import Path
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# Hardware Tuning for your 2 Cores / 4 Threads CPU
MAX_WORKERS = 3  

# In-Process Flat File Database Paths
SQLITE_PATH = str(BASE_DIR / "financial_rag_registry.db")
CHROMA_PATH = str(BASE_DIR / "chroma_vector_db")
KUZU_PATH = str(BASE_DIR / "kuzu_graph_db")

# API Keys loaded from OS Environment
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
HF_API_KEY = os.getenv("HF_API_KEY")

print(f"[BOOTSTRAP] Configuration loaded. Hardware restricted to {MAX_WORKERS} threads for safety.")