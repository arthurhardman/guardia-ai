"""Anonimização com o Azure Language (detecção de PII), seguida das regras locais.

Ligada com GUARDIA_PII_BACKEND=azure. Atenção à troca de privacidade: com o Azure, o
relato BRUTO sai da máquina e vai ao recurso no Azure (Brasil Sul) para ser mascarado.
Se o Azure falhar (timeout, chave inválida, cota F0 esgotada), usamos só as regras locais
e registramos o motivo — o relato bruto nunca segue para a LLM.
"""
from collections import Counter

import httpx

from guardia.config import Settings
from guardia.safety.anonymize import AnonResult, anonymize

API_VERSION = "2023-04-01"
# Só o que é dado pessoal no relato. Sem DateTime: "ontem" importa para a análise.
CATEGORIAS = {"Person": "NOME", "PhoneNumber": "TELEFONE", "Email": "EMAIL", "Address": "ENDERECO",
              "BRCPFNumber": "CPF", "IPAddress": "IP"}


class AzurePII:
    def __init__(self, endpoint: str, key: str, transport: httpx.BaseTransport | None = None,
                 timeout: float = 10):
        self._url = endpoint.rstrip("/") + "/language/:analyze-text"
        self._client = httpx.Client(transport=transport, timeout=timeout,
                                    headers={"Ocp-Apim-Subscription-Key": key})

    def mascarar(self, texto: str) -> AnonResult:
        """Só a parte do Azure. Levanta exceção em qualquer falha."""
        corpo = {"kind": "PiiEntityRecognition",
                 # stringIndexType é parâmetro da TAREFA (no corpo): offsets em code points, iguais
                 # aos índices de str do Python. Na URL ele é ignorado e o padrão vira grafemas.
                 "parameters": {"modelVersion": "latest", "piiCategories": list(CATEGORIAS),
                                "stringIndexType": "UnicodeCodePoint"},
                 "analysisInput": {"documents": [{"id": "1", "language": "pt", "text": texto}]}}
        r = self._client.post(self._url, json=corpo, params={"api-version": API_VERSION})
        r.raise_for_status()
        res = r.json()["results"]
        if res.get("errors") or not res.get("documents"):
            raise RuntimeError("documento recusado pelo Azure")
        entidades = [e for e in res["documents"][0]["entities"] if e["category"] in CATEGORIAS]
        original = texto
        for e in entidades:  # o trecho apontado tem de ser o próprio dado; senão cortaríamos um nome pela metade
            if original[e["offset"]: e["offset"] + e["length"]] != e["text"]:
                raise RuntimeError("offsets do Azure não batem com o texto")
        entidades.sort(key=lambda e: e["offset"], reverse=True)
        cont: Counter = Counter()
        for e in entidades:  # do fim para o começo: trocar não desloca os offsets seguintes
            rotulo = CATEGORIAS[e["category"]]
            texto = texto[: e["offset"]] + f"[{rotulo}]" + texto[e["offset"] + e["length"]:]
            cont[rotulo] += 1
        return AnonResult(texto=texto, contagem=dict(cont))


def anonimizar_relato(texto: str, azure: AzurePII | None) -> tuple[AnonResult, str | None]:
    """Azure (se configurado) e depois as regras locais por cima. Devolve (resultado, erro)."""
    if azure is None:
        return anonymize(texto), None
    try:
        primeiro = azure.mascarar(texto)
    except Exception as e:  # a mensagem não inclui o texto: só o tipo e o status
        status = getattr(getattr(e, "response", None), "status_code", None)
        motivo = f"{type(e).__name__}" + (f" {status}" if status else "")
        return anonymize(texto), f"Azure indisponível ({motivo}); usei as regras locais"
    segundo = anonymize(primeiro.texto)
    return AnonResult(texto=segundo.texto,
                      contagem=dict(Counter(primeiro.contagem) + Counter(segundo.contagem))), None


def build_pii(s: Settings) -> AzurePII | None:
    if s.pii_backend != "azure" or not s.azure_language_endpoint or s.azure_language_key is None:
        return None
    return AzurePII(s.azure_language_endpoint, s.azure_language_key.get_secret_value())
