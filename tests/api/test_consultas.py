from tests.api.conftest import ALTO

DEC = {"acao": "aceitar", "classe_final": "high risk", "indicadores_finais": [],
       "justificativa": "Concordo com a sugestão.", "profissional": "Enf. Teste"}


def _analise(client, relato=""):
    return client.post("/api/analises", json={"vitals": ALTO, "relato": relato}).json()["analise_id"]


def test_perguntar_with_ingested_kb(client):
    r = client.post("/api/protocolos/perguntar", json={"pergunta": "quando encaminhar gestante hipertensa?", "contexto": "todos"})
    assert r.status_code == 200
    b = r.json()
    assert b["trechos"] and b["trechos"][0]["citacao"].startswith("[")
    assert b["erro"] is None
    assert b["resposta"].rstrip().endswith("conduta é da profissional responsável.")


def test_perguntar_context_filter(client):
    b = client.post("/api/protocolos/perguntar", json={"pergunta": "medida protetiva", "contexto": "seguranca"}).json()
    assert {t["arquivo"] for t in b["trechos"]} == {"lei.pdf"}


def test_perguntar_empty_index_reports_error(client_sem_kb):
    b = client_sem_kb.post("/api/protocolos/perguntar", json={"pergunta": "hipertensão", "contexto": "todos"}).json()
    assert b["trechos"] == [] and "não carregada" in b["erro"]


def test_perguntar_too_short_422(client):
    r = client.post("/api/protocolos/perguntar", json={"pergunta": "a"})
    assert r.status_code == 422 and "Pergunta" in r.text


def test_auditoria_lists_latest_first_and_rate(client):
    a1 = _analise(client)
    a2 = _analise(client, "Ele me ameaça.")
    client.post(f"/api/analises/{a2}/decisao", json={**DEC, "acao": "descartar"})
    b = client.get("/api/auditoria").json()
    assert b["total"] == 2 and b["com_decisao"] == 1
    assert [i["id"] for i in b["itens"]] == [a2, a1]
    assert b["itens"][0]["decisao"]["acao"] == "descartar" and b["itens"][1]["decisao"] is None
    assert b["taxa_correcao"] == 1.0


def test_second_decision_wins(client):
    a = _analise(client)
    client.post(f"/api/analises/{a}/decisao", json={**DEC, "acao": "descartar"})
    client.post(f"/api/analises/{a}/decisao", json=DEC)
    b = client.get("/api/auditoria").json()
    assert b["com_decisao"] == 1
    assert b["itens"][0]["decisao"]["acao"] == "aceitar"
    assert b["taxa_correcao"] == 0.0


def test_bastidores_graph_and_config_without_secret(client):
    r = client.get("/api/bastidores")
    b = r.json()
    arestas = [(a["origem"], a["destino"]) for a in b["arestas"]]
    assert ("explicar", "buscar_protocolos") in arestas
    assert sum(a["condicional"] for a in b["arestas"]) == 2
    assert "graph" in b["mermaid"] or "flowchart" in b["mermaid"]
    assert b["config"]["llm_backend"] == "mock"
    assert "anthropic_api_key\"" not in r.text
    assert b["modelo"]["model_name"]


def test_fonar_catalog(client):
    cat = client.get("/api/fonar").json()
    assert len(cat) == 16
    am = next(i for i in cat if i["codigo"] == "AMEACA_MORTE")
    assert am["grave"] is True and am["pergunta"]
