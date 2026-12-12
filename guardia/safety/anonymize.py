"""Anonimização do relato antes de qualquer envio à LLM ou gravação em auditoria (LGPD).

Abordagem por regras (regex + lista de nomes). É simples e explicável, mas não
pega tudo — por isso o diferencial da Tarefa 15 (Azure Language PII).
"""
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel

_NOMES_FILE = Path(__file__).resolve().parents[2] / "data" / "nomes_comuns.txt"

# A ordem importa: CPF antes de telefone (ambos são sequências de dígitos).
_PADROES: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("CPF", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")),
    ("DATA", re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b")),
    ("CEP", re.compile(r"\b\d{5}-\d{3}\b")),
    ("TELEFONE", re.compile(r"(?:\(?\b\d{2}\)?\s?)?\b9?\d{4}-?\d{4}\b")),
    ("ENDERECO", re.compile(
        r"\b(?:Rua|R\.|Avenida|Av\.|Travessa|Alameda|Estrada|Rodovia)\s+[^,.\n]+(?:,\s*(?:n[ºo°.]?\s*)?\d+)?",
        re.IGNORECASE)),
]

# Palavra capitalizada logo depois destes gatilhos é tratada como nome.
_GATILHOS = (r"me chamo|meu nome é|meu nome e|marido|esposo|companheiro|namorado|ex|"
             r"ex-marido|ex-companheiro|filho|filha|irmão|irmã|pai|mãe|sogro|sogra|"
             r"sr\.|sra\.|senhor|senhora|dona|seu")
_NOME_APOS_GATILHO = re.compile(rf"(?i:\b(?:{_GATILHOS}))\s+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+)")
_PROTEGIDOS = ["Lei Maria da Penha", "Maria da Penha"]
_MAIUSC = r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+"
_SOBRENOMES = re.compile(rf"\[NOME\](?:\s+(?:(?:da|de|do|dos|das|e)\s+)?{_MAIUSC})+")


@lru_cache
def _nomes() -> frozenset[str]:
    linhas = _NOMES_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(l.strip() for l in linhas if l.strip() and not l.startswith("#"))


class AnonResult(BaseModel):
    texto: str
    contagem: dict[str, int]


def anonymize(text: str) -> AnonResult:
    cont: Counter = Counter()
    # Protege expressões que contêm nomes mas não são dados pessoais.
    guard = {f"\x00{i}\x00": p for i, p in enumerate(_PROTEGIDOS)}
    for k, p in guard.items():
        text = text.replace(p, k)

    for rotulo, rx in _PADROES:
        text, n = rx.subn(f"[{rotulo}]", text)
        cont[rotulo] += n

    def _troca_gatilho(m: re.Match) -> str:
        cont["NOME"] += 1
        return m.group(0)[: m.start(1) - m.start(0)] + "[NOME]"

    text = _NOME_APOS_GATILHO.sub(_troca_gatilho, text)

    nomes = _nomes()

    def _troca_lista(m: re.Match) -> str:
        if m.group(0) in nomes:
            cont["NOME"] += 1
            return "[NOME]"
        return m.group(0)

    text = re.sub(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+\b", _troca_lista, text)

    # Sobrenomes: palavras capitalizadas (com da/de/do/dos/das/e) logo depois de um [NOME].
    def _troca_sobrenome(m: re.Match) -> str:
        return "[NOME]"

    text = _SOBRENOMES.sub(_troca_sobrenome, text)

    for k, p in guard.items():
        text = text.replace(k, p)
    return AnonResult(texto=text, contagem={k: v for k, v in cont.items() if v})
