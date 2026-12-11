from langchain_core.language_models.chat_models import BaseChatModel

from agentic_pm.config import get_settings


def get_llm(temperature: float = 0.0) -> BaseChatModel:
    """Return the chat model selected by LLM_PROVIDER (groq or ollama)."""
    s = get_settings()
    if s.llm_provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=s.groq_model,
            api_key=s.groq_api_key,
            temperature=temperature,
        )
    if s.llm_provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=s.ollama_model,
            base_url=s.ollama_base_url,
            temperature=temperature,
            reasoning=False,
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {s.llm_provider}")
