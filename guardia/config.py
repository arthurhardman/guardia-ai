"""Configuração central da Guardiã AI.

Toda configuração vem daqui. A ordem de prioridade é:
1. variáveis de ambiente (ex.: GUARDIA_RAG_TOP_K=7);
2. arquivo .env na raiz do projeto;
3. os valores padrão declarados abaixo.
"""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GUARDIA_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # LLM
    llm_backend: Literal["claude", "ollama", "mock"] = "claude"
    llm_model: str = "claude-haiku-5-5"
    ollama_model: str = "llama3.1:8b"
    llm_temperature: float = 0.2
    # A chave segue o nome padrão da Anthropic (sem o prefixo GUARDIA_).
    anthropic_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("ANTHROPIC_API_KEY", "anthropic_api_key")
    )

    # RAG
    rag_top_k: int = 4
    chroma_dir: Path = Path("chroma")
    kb_dir: Path = Path("data/kb")
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # Machine Learning
    model_path: Path = Path("models/risk_model.joblib")
    high_risk_threshold: float = 0.35
    # Detector de sinais vitais fora do padrão do treino (gerado por scripts/train.py)
    anomaly_path: Path = Path("models/anomaly.joblib")

    # Auditoria e logs
    audit_path: Path = Path("audit/audit.jsonl")
    log_level: str = "INFO"

    # API: origens liberadas no CORS (o Vite de desenvolvimento roda em outra porta)
    cors_origins: list[str] = ["http://localhost:5173"]

    def public_dict(self) -> dict:
        """Configuração em uso, sem segredos (aba Bastidores e auditoria)."""
        data = self.model_dump(mode="json", exclude={"anthropic_api_key"})
        data["anthropic_api_key_definida"] = self.anthropic_api_key is not None
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
