"""Redação do parecer para a profissional e respostas sobre os protocolos."""
from typing import Protocol

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from guardia.llm.prompts import (PARECER_SYSTEM, PERGUNTA_SYSTEM, formatar_contexto_parecer,
                                 formatar_trechos)
from guardia.llm.schemas import AnaliseRelato, Trecho
from guardia.ml.anomaly import AnomaliaResult
from guardia.ml.predictor import RiskPrediction

INSUFICIENTE = "Informação insuficiente nos protocolos consultados."


class ParecerContexto(BaseModel):
    predicao: RiskPrediction
    analise: AnaliseRelato | None
    trechos: list[Trecho]
    prioridade: bool
    anomalia: AnomaliaResult | None = None


class ParecerWriter(Protocol):
    ultimo_prompt: str

    def escrever(self, ctx: ParecerContexto) -> str: ...

    def responder(self, pergunta: str, trechos: list[Trecho]) -> str: ...


class LLMParecerWriter:
    def __init__(self, chat):
        self._chat = chat
        self.ultimo_prompt = ""

    def _call(self, system: str, user: str) -> str:
        self.ultimo_prompt = f"{system}\n\n{user}"
        out = self._chat.invoke([SystemMessage(system), HumanMessage(user)])
        texto = out.content if isinstance(out.content, str) else "".join(
            b.get("text", "") for b in out.content if isinstance(b, dict))
        if not texto.strip():
            motivo = out.response_metadata.get("stop_reason", "desconhecido")
            raise RuntimeError(f"LLM respondeu sem texto (motivo: {motivo})")
        return texto

    def escrever(self, ctx: ParecerContexto) -> str:
        return self._call(PARECER_SYSTEM, formatar_contexto_parecer(ctx))

    def responder(self, pergunta: str, trechos: list[Trecho]) -> str:
        if not trechos:
            return INSUFICIENTE
        return self._call(PERGUNTA_SYSTEM, f"Pergunta: {pergunta}\n\nTrechos:\n{formatar_trechos(trechos)}")


class MockParecerWriter:
    """Monta um parecer por template a partir do contexto. Sem rede."""

    def __init__(self):
        self.ultimo_prompt = ""

    def escrever(self, ctx: ParecerContexto) -> str:
        self.ultimo_prompt = f"{PARECER_SYSTEM}\n\n{formatar_contexto_parecer(ctx)}"
        p = ctx.predicao
        fatores = ", ".join(f.rotulo for f in p.fatores[:3])
        ind = ", ".join(i.codigo for i in ctx.analise.indicadores) if ctx.analise else "sem relato"
        prot = "\n".join(f"- {t.texto[:160]} {t.citacao()}" for t in ctx.trechos[:3]) or INSUFICIENTE
        atencao = ("**Atenção** [mock]: sinais vitais fora do padrão dos dados de treino; "
                   "a previsão é menos confiável.\n\n") if ctx.anomalia and ctx.anomalia.alerta else ""
        return (f"{atencao}**Síntese** [mock]: modelo sugere **{p.classe}** "
                f"(P alto = {p.probabilidades['high risk']:.0%}).\n\n"
                f"**Fatores do modelo:** {fatores}.\n\n**Pontos de atenção no relato:** {ind or 'nenhum'}.\n\n"
                f"**O que dizem os protocolos:**\n{prot}\n\n**Lacunas de informação:** idade gestacional, "
                f"histórico obstétrico e exames laboratoriais não informados.")

    def responder(self, pergunta: str, trechos: list[Trecho]) -> str:
        self.ultimo_prompt = f"{PERGUNTA_SYSTEM}\n\nPergunta: {pergunta}"
        if not trechos:
            return INSUFICIENTE
        return "[mock] " + "\n".join(f"- {t.texto[:200]} {t.citacao()}" for t in trechos)
