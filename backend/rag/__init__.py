"""
backend/rag/__init__.py
 
Exports the two main classes for the RAG layer:
  - Retriever: embed new incident → find matching cluster via FAISS
  - Responder: load runbook → adapt with LLM → return structured response
"""
 
from .retriever import Retriever
from .responder import Responder