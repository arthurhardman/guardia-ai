import threading

from guardia.safety.guardrails import AVISO
from tests.api.conftest import ALTO

RELATO = "Meu companheiro Ricardo bebe muito. Semana passada ele me empurrou e disse que se eu for embora ele me mata."
DECISAO = {"acao": "ajustar", "classe_final": "high risk", "indicadores_finais": ["AMEACA_MORTE"],
           "justificativa": "Confirmei a ameaça na consulta.", "profissional": "Enf. Teste"}


def test_full_journey_analysis_then_decision(client):
    r = client.post("/api/analises", json={"vitals": ALTO, "relato": RELATO})
    assert r.status_code == 200, r.text
    a = r.json()
    assert a["predicao"]["classe"] == "high risk"
    assert a["prioridade"] is True
    assert a["parecer"].rstrip().endswith(AVISO)
    assert len(a["trace"]) == 9
    assert "anomalia" in a
    assert "AMEACA_MORTE" in [i["codigo"] for i in a["analise"]["indicadores"]]
    assert a["trechos"] and "citacao" in a["trechos"][0]
    d = client.post(f"/api/analises/{a['analise_id']}/decisao", json=DECISAO)
    assert d.status_code == 201
    g = client.get(f"/api/analises/{a['analise_id']}").json()
    assert g["decisao"]["acao"] == "ajustar"
    assert g["analise"]["classe_sugerida"] == "high risk"


def test_invalid_vitals_422_portuguese(client):
    r = client.post("/api/analises", json={"vitals": {**ALTO, "pa_sistolica": 120, "pa_diastolica": 150}, "relato": ""})
    assert r.status_code == 422
    assert "menor que" in r.text


def test_out_of_range_vitals_422_portuguese(client):
    r = client.post("/api/analises", json={"vitals": {**ALTO, "freq_cardiaca": 400}, "relato": ""})
    assert r.status_code == 422
    assert "deve estar entre" in r.text


def test_response_never_contains_raw_relato_or_pii(client):
    relato = "Meu CPF é 123.456.789-09 e meu marido Ricardo me ameaça."
    r = client.post("/api/analises", json={"vitals": ALTO, "relato": relato})
    assert r.status_code == 200
    for texto in (r.text, client.get(f"/api/analises/{r.json()['analise_id']}").text):
        assert "123.456.789-09" not in texto
        assert "Ricardo" not in texto
    assert "relato" not in r.json()


def test_unknown_id_404(client):
    assert client.get("/api/analises/nao-existe").status_code == 404
    assert client.post("/api/analises/nao-existe/decisao", json=DECISAO).status_code == 404


def test_short_justification_422(client):
    a = client.post("/api/analises", json={"vitals": ALTO, "relato": ""}).json()
    r = client.post(f"/api/analises/{a['analise_id']}/decisao", json={**DECISAO, "justificativa": "curta"})
    assert r.status_code == 422


def test_concurrent_prompts_belong_to_own_request(client):
    relatos = {"um": "Ele controla meu celular e não me deixa sair sozinha.",
               "dois": "Ele bebe todo dia e grita comigo quando chega em casa."}
    out = {}

    def run(k):
        out[k] = client.post("/api/analises", json={"vitals": ALTO, "relato": relatos[k]}).json()

    ts = [threading.Thread(target=run, args=(k,)) for k in relatos]
    [t.start() for t in ts]
    [t.join() for t in ts]
    for k, texto in relatos.items():
        assert texto in out[k]["prompts"]["analisador"]
        assert out[k]["relato_anon"] in out[k]["prompts"]["analisador"]


def test_saude_and_exemplos(client_sem_kb):
    s = client_sem_kb.get("/api/saude").json()
    assert s["status"] == "ok" and s["trechos_indice"] == 0 and s["llm_backend"] == "mock"
    nomes = [e["nome"] for e in client_sem_kb.get("/api/exemplos").json()]
    assert "caso_alto_risco" in nomes


def test_type_errors_come_back_in_portuguese(client):
    v = dict(ALTO, idade=30.5)
    r = client.post("/api/analises", json={"vitals": v, "relato": ""})
    assert r.status_code == 422
    msg = " ".join(r.json()["detail"])
    assert "Input should" not in msg and "idade" in msg and "inteiro" in msg
    r = client.post("/api/analises", content=b"{nao-json", headers={"content-type": "application/json"})
    assert r.status_code == 422 and "JSON" in r.json()["detail"][0] and "inválido" in r.json()["detail"][0]
