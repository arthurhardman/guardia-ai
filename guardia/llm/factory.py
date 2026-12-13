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
        # Sem `temperature`: os modelos Claude atuais recusam esse parâmetro (erro 400).
        # Raciocínio estendido desligado: ligado, ele consumia os 1500 tokens e o texto saía vazio.
        return ChatAnthropic(model=s.llm_model, api_key=s.anthropic_api_key,
                             max_tokens=1500, timeout=60, thinking={"type": "disabled"})
    if s.llm_backend == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=s.ollama_model, temperature=s.llm_temperature)
    raise ValueError("backend 'mock' não usa ChatModel; use build_components()")


class LLMIndisponivel:
    """Usado quando a LLM não pode ser criada (ex.: sem chave). Cada chamada falha com a
    mensagem de configuração, e o grafo segue com ML + RAG ("LLM indisponível")."""

    def __init__(self, motivo: str):
        self.motivo = motivo
        self.ultimo_prompt = ""

    def analisar(self, relato_anon: str):
        raise RuntimeError(self.motivo)

    def escrever(self, ctx):
        raise RuntimeError(self.motivo)

    def responder(self, pergunta, trechos):
        raise RuntimeError(self.motivo)


def build_components(s: Settings) -> tuple[RelatoAnalyzer, ParecerWriter]:
    if s.llm_backend == "mock":
        return MockRelatoAnalyzer(), MockParecerWriter()
    try:
        chat = get_chat_model(s)
    except ValueError as e:
        indisponivel = LLMIndisponivel(str(e))
        return indisponivel, indisponivel
    return LLMRelatoAnalyzer(chat), LLMParecerWriter(chat)
