"""Análise do relato: resumo + indicadores FONAR com evidência literal."""
import re
import sys
from typing import Protocol

from langchain_core.messages import HumanMessage, SystemMessage

from guardia.llm.prompts import RELATO_SYSTEM
from guardia.llm.schemas import AnaliseRelato, IndicadorEncontrado
from guardia.safety.fonar import FONAR_INDICADORES, codigos_validos


class RelatoAnalyzer(Protocol):
    ultimo_prompt: str

    def analisar(self, relato_anon: str) -> AnaliseRelato: ...


def _validar(analise: AnaliseRelato, relato: str) -> AnaliseRelato:
    """Descarta o que a LLM pode ter inventado: código fora do catálogo ou evidência
    que não está no relato."""
    validos = codigos_validos()
    alvo = relato.lower()
    analise.indicadores = [i for i in analise.indicadores
                           if i.codigo in validos and i.evidencia.strip().lower() in alvo]
    return analise


class LLMRelatoAnalyzer:
    system_prompt = RELATO_SYSTEM

    def __init__(self, chat):
        self._chain = chat.with_structured_output(AnaliseRelato)
        self.ultimo_prompt = ""

    def analisar(self, relato_anon: str) -> AnaliseRelato:
        msgs = [SystemMessage(self.system_prompt), HumanMessage(f"Relato:\n\"\"\"\n{relato_anon}\n\"\"\"")]
        self.ultimo_prompt = f"{self.system_prompt}\n\n{msgs[1].content}"
        return _validar(self._chain.invoke(msgs), relato_anon)


class MockRelatoAnalyzer:
    """Determinístico, por palavras-chave. Usado em testes e na demo sem chave."""

    def __init__(self):
        self.ultimo_prompt = ""

    def analisar(self, relato_anon: str) -> AnaliseRelato:
        self.ultimo_prompt = f"{RELATO_SYSTEM}\n\nRelato:\n{relato_anon}"
        frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", relato_anon) if f.strip()]
        achados = []
        for ind in FONAR_INDICADORES:
            for frase in frases:
                if any(k in frase.lower() for k in ind.palavras_chave):
                    achados.append(IndicadorEncontrado(codigo=ind.codigo, evidencia=frase, confianca="media"))
                    break
        resumo = " ".join(frases[:2]) if frases else ""
        return AnaliseRelato(resumo=f"[mock] {resumo}", indicadores=achados,
                             informacao_suficiente=len(relato_anon.split()) >= 8)


if __name__ == "__main__":  # python -m guardia.llm.relato "texto"
    from guardia.config import get_settings
    from guardia.llm.factory import build_components
    analyzer, _ = build_components(get_settings())
    print(analyzer.analisar(" ".join(sys.argv[1:])).model_dump_json(indent=2))
