from langchain_core.embeddings import Embeddings

from agentic_pm.config import get_settings


def get_embeddings() -> Embeddings:
    """Open-weight multilingual embeddings served by Ollama (default: bge-m3)."""
    from langchain_ollama import OllamaEmbeddings

    s = get_settings()
    return OllamaEmbeddings(model=s.embedding_model, base_url=s.ollama_base_url)
