import os
from dotenv import load_dotenv

load_dotenv()

# Anchor file paths to THIS package directory, not the process CWD. uvicorn runs
# from backend/, so a relative "./chroma_db" would resolve to backend/chroma_db
# and miss the store. Building absolute paths keeps it robust regardless of CWD.
_BASE = os.path.dirname(os.path.abspath(__file__))

# --- LLM ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL = "llama-3.3-70b-versatile"

# --- Embeddings ---
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# --- Vector store ---
CHROMA_COLLECTION = "rulesbot"
CHROMA_PATH = os.path.join(_BASE, "chroma_db")

# --- Retrieval ---
N_RESULTS = 3

# --- Documents ---
DOCS_PATH = os.path.join(_BASE, "documents")
