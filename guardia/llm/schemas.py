"""Estruturas trocadas entre LLM, RAG e grafo."""
from typing import Literal

from pydantic import BaseModel, Field


class Trecho(BaseModel):
    """Um pedaço de documento recuperado pelo RAG."""
    doc: str          # nome amigável (de data/kb/FONTES.md)
    arquivo: str
    pagina: int       # 1-based
    texto: str
    score: float      # similaridade (maior = mais parecido)

    def citacao(self) -> str:
        return f"[{self.doc}, p. {self.pagina}]"


class IndicadorEncontrado(BaseModel):
    codigo: str = Field(description="Código do indicador, exatamente como no catálogo")
    evidencia: str = Field(description="Trecho LITERAL do relato que sustenta o indicador")
    confianca: Literal["baixa", "media", "alta"]


class AnaliseRelato(BaseModel):
    resumo: str = Field(description="Resumo objetivo do relato em até 4 frases, sem julgamentos")
    indicadores: list[IndicadorEncontrado] = Field(default_factory=list)
    informacao_suficiente: bool = Field(
        description="False se o relato for vago demais para avaliar risco de violência")
