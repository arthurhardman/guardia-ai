"""Escolhe e constrói os componentes de LLM a partir da configuração."""
from langchain_core.language_models import BaseChatModel

from guardia.config import Settings
from guardia.llm.parecer import LLMParecerWriter, MockParecerWriter, ParecerWriter
from guardia.llm.relato import LLMRelatoAnalyzer, MockRelatoAnalyzer, RelatoAnalyzer


def get_chat_model(s: Settings) -> BaseChatModel:
    if s.llm_backend == "claude":
        if s.anthropic_api_key is None:
            raise ValueError("GUARDIA_LLM_BACKEND=claude exige ANTHROPIC_API_KEY no .env")
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=s.llm_model, temperature=s.llm_temperature,
                             api_key=s.anthropic_api_key, max_tokens=1500, timeout=60)
    if s.llm_backend == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=s.ollama_model, temperature=s.llm_temperature)
    raise ValueError("backend 'mock' não usa ChatModel; use build_components()")


def build_components(s: Settings) -> tuple[RelatoAnalyzer, ParecerWriter]:
    if s.llm_backend == "mock":
        return MockRelatoAnalyzer(), MockParecerWriter()
    chat = get_chat_model(s)
    return LLMRelatoAnalyzer(chat), LLMParecerWriter(chat)
