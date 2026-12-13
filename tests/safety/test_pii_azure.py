import json

import httpx

from guardia.config import Settings
from guardia.safety.pii_azure import AzurePII, anonimizar_relato, build_pii

ENDPOINT = "https://exemplo.cognitiveservices.azure.com/"


def _resposta(entidades: list[dict]) -> dict:
    return {"kind": "PiiEntityRecognitionResults",
            "results": {"documents": [{"id": "1", "entities": entidades, "warnings": []}], "errors": []}}


def _ent(texto: str, trecho: str, categoria: str) -> dict:
    return {"text": trecho, "category": categoria, "offset": texto.index(trecho), "length": len(trecho),
            "confidenceScore": 0.9}


def _azure(handler) -> AzurePII:
    return AzurePII(ENDPOINT, "chave-teste", transport=httpx.MockTransport(handler))


def _fixo(entidades_por_texto):
    def handler(req: httpx.Request) -> httpx.Response:
        texto = json.loads(req.content)["analysisInput"]["documents"][0]["text"]
        return httpx.Response(200, json=_resposta(entidades_por_texto(texto)))
    return handler


def test_entidades_viram_rotulos():
    az = _azure(_fixo(lambda t: [_ent(t, "Joana Prado", "Person"), _ent(t, "11 98888-7777", "PhoneNumber")]))
    r = az.mascarar("Sou Joana Prado, ligue 11 98888-7777")
    assert r.texto == "Sou [NOME], ligue [TELEFONE]"
    assert r.contagem == {"NOME": 1, "TELEFONE": 1}


def test_offsets_com_acentos_e_emoji():
    texto = "Conceição 💜 disse que Raimundo me bate"
    az = _azure(_fixo(lambda t: [_ent(t, "Raimundo", "Person")]))
    assert az.mascarar(texto).texto == "Conceição 💜 disse que [NOME] me bate"


def test_pedido_usa_categorias_e_chave():
    pedidos = []

    def handler(req):
        pedidos.append(req)
        return httpx.Response(200, json=_resposta([]))

    _azure(handler).mascarar("texto qualquer")
    req = pedidos[0]
    corpo = json.loads(req.content)
    assert req.headers["Ocp-Apim-Subscription-Key"] == "chave-teste"
    assert str(req.url).startswith(ENDPOINT + "language/:analyze-text")
    # Parâmetro da TAREFA (no corpo); na URL é ignorado e o padrão vira grafemas (TextElements_v8).
    assert corpo["parameters"]["stringIndexType"] == "UnicodeCodePoint"
    assert corpo["kind"] == "PiiEntityRecognition"
    assert corpo["analysisInput"]["documents"][0]["language"] == "pt"
    cats = corpo["parameters"]["piiCategories"]
    assert "BRCPFNumber" in cats and "Person" in cats
    assert "DateTime" not in cats  # "ontem" importa para a análise do relato


def test_regras_rodam_depois_do_azure():
    az = _azure(_fixo(lambda t: []))
    r, erro = anonimizar_relato("meu CPF é 123.456.789-09", az)
    assert "[CPF]" in r.texto and erro is None


def test_contagens_somadas():
    az = _azure(_fixo(lambda t: [_ent(t, "Joana Prado", "Person")] if "Joana" in t else []))
    r, _ = anonimizar_relato("Sou Joana Prado, CPF 123.456.789-09", az)
    assert r.contagem == {"NOME": 1, "CPF": 1}


def test_azure_falha_cai_nas_regras():
    az = _azure(lambda req: httpx.Response(401, json={"error": {"code": "401", "message": "chave inválida"}}))
    texto = "Meu marido Carlos me bate, CPF 123.456.789-09"
    r, erro = anonimizar_relato(texto, az)
    assert "[CPF]" in r.texto and "Carlos" not in r.texto
    assert erro and "Azure indisponível" in erro
    assert "Carlos" not in erro and "123.456" not in erro


def test_erro_no_documento_cai_nas_regras():
    def handler(req):
        return httpx.Response(200, json={"results": {"documents": [], "errors": [
            {"id": "1", "error": {"code": "InvalidArgument", "message": "x"}}]}})
    r, erro = anonimizar_relato("CPF 123.456.789-09", _azure(handler))
    assert "[CPF]" in r.texto and "Azure indisponível" in erro


def test_sem_azure_usa_so_regras():
    r, erro = anonimizar_relato("CPF 123.456.789-09", None)
    assert r.texto == "CPF [CPF]" and erro is None


def test_build_pii():
    assert build_pii(Settings(_env_file=None)) is None
    assert build_pii(Settings(_env_file=None, pii_backend="azure")) is None  # sem chave
    s = Settings(_env_file=None, pii_backend="azure", azure_language_endpoint=ENDPOINT, azure_language_key="k")
    assert isinstance(build_pii(s), AzurePII)


def test_offset_que_nao_bate_cai_nas_regras():
    # Se o Azure contar offsets de outro jeito (grafemas, NFD), o trecho apontado não é o nome:
    # trocar cortaria o nome pela metade ("[NOME]undo"). Melhor recusar e usar as regras.
    texto = "Família 👨‍👩‍👧 disse que Raimundo me bate"
    errado = texto.index("Raimundo") - 4  # deslocado, como se o emoji contasse 1
    az = _azure(_fixo(lambda t: [{"text": "Raimundo", "category": "Person", "offset": errado, "length": 8,
                                  "confidenceScore": 0.9}]))
    r, erro = anonimizar_relato(texto, az)
    assert "undo" not in r.texto.replace("[NOME]", "")
    assert erro and "Azure indisponível" in erro
