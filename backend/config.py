# backend/config.py
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"), override=True)
class Config:
    OPENAI_API_KEY:    str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL:   str = os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1")
    EMBEDDING_MODEL:   str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    FAISS_INDEX_DIR:   str = os.getenv("FAISS_INDEX_PATH", "./data/faiss_index")
    RUNBOOKS_DIR:      str = os.getenv("RUNBOOKS_PATH", "./data/generated_runbooks")
    INCIDENTS_DIR:     str = os.getenv("INCIDENTS_PATH", "./data/sample_incidents")
    MONGO_URI:         str = os.getenv("MONGO_URI", "mongodb://localhost:27017")