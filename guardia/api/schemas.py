"""Contratos da API: o que entra e o que sai de cada rota (o front espelha estes tipos)."""
from typing import Literal

from pydantic import BaseModel, Field

from guardia.llm.schemas import AnaliseRelato, Trecho
from guardia.ml.anomaly import AnomaliaResult
from guardia.ml.predictor import RiskPrediction, Vitals


class AnaliseIn(BaseModel):
    vitals: Vitals
    relato: str = ""


class TrechoOut(BaseModel):
    doc: str
    arquivo: str
    pagina: int
    texto: str
    score: float
    citacao: str

    @classmethod
    def de(cls, t: Trecho) -> "TrechoOut":
        return cls(**t.model_dump(), citacao=t.citacao())


class TraceOut(BaseModel):
    no: str
    entrada_resumo: str
    saida_resumo: str
    ms: float


class Prompts(BaseModel):
    analisador: str = ""
    redator: str = ""


class AnaliseOut(BaseModel):
    """Resultado de uma análise. Nunca inclui o relato bruto — só o anonimizado."""
    analise_id: str
    predicao: RiskPrediction
    anomalia: AnomaliaResult | None
    analise: AnaliseRelato | None
    trechos: list[TrechoOut]
    parecer: str
    prioridade: bool
    relato_anon: str
    anon_contagem: dict[str, int]
    consulta_rag: str
    guardrail_removidos: list[str]
    erros: list[str]
    trace: list[TraceOut]
    prompts: Prompts


class Saude(BaseModel):
    status: Literal["ok"] = "ok"
    llm_backend: str
    trechos_indice: int
    transcricao: bool = False


class Exemplo(BaseModel):
    nome: str
    vitals: dict
    relato: str


class PerguntaIn(BaseModel):
    pergunta: str = Field(min_length=3)
    contexto: Literal["todos", "saude", "seguranca"] = "todos"


class PerguntaOut(BaseModel):
    resposta: str
    trechos: list[TrechoOut]
    erro: str | None = None
