# config/settings.py
import os
from pathlib import Path
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Force-create the data folder if it doesn't exist yet
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Hardware Tuning for your 2 Cores / 4 Threads CPU
MAX_WORKERS = 3  

# Unified In-Process Database Paths inside the /data folder
SQLITE_PATH = str(DATA_DIR / "financial_rag_registry.db")
CHROMA_PATH = str(DATA_DIR / "chroma_vector_db")
GRAPH_PATH = str(DATA_DIR / "graph_store.gpickle")

# API Keys loaded from OS Environment for Free-Tier Execution
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
HF_API_KEY = os.getenv("HF_API_KEY")

print(f"[BOOTSTRAP] Configuration loaded. Databases directed to /data. Hardware restricted to {MAX_WORKERS} threads.")