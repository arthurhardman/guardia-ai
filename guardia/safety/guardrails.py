"""Guardrail de saída: nenhuma resposta sai com prescrição, dose ou diagnóstico categórico."""
import re

from pydantic import BaseModel

AVISO = ("Análise de apoio gerada por IA. Não é diagnóstico nem decisão: "
         "a conduta é da profissional responsável.")

_PROIBIDOS = [
    re.compile(r"\d+\s?(mg|ml|mcg|g/dia|comprimid)", re.IGNORECASE),
    re.compile(r"\b(tome|tomar|prescrevo|prescrever|administre|administrar|inicie|iniciar)\b.*\b(mg|dose|comprimid|medica)", re.IGNORECASE),
    re.compile(r"\b(ela|a paciente|a gestante)\s+(tem|possui|está com|apresenta diagnóstico de)\s+(pré-eclâmpsia|eclâmpsia|diabetes|hipertensão)", re.IGNORECASE),
    re.compile(r"\bo diagnóstico é\b", re.IGNORECASE),
]
_FRASES = re.compile(r"(?<=[.!?])\s+")


class GuardrailResult(BaseModel):
    texto: str
    removidos: list[str]


def sanitize_output(texto: str) -> GuardrailResult:
    corpo = texto.replace(AVISO, "").strip()
    linhas, removidos = [], []
    for linha in corpo.split("\n"):
        mantidas = []
        for frase in _FRASES.split(linha.strip()):
            if not frase:
                continue
            (removidos if any(p.search(frase) for p in _PROIBIDOS) else mantidas).append(frase)
        if mantidas or not linha.strip():
            linhas.append(" ".join(mantidas))
    final = "\n".join(linhas).strip()
    return GuardrailResult(texto=(final + "\n\n" if final else "") + AVISO, removidos=removidos)
