import pytest

from guardia.audit import AuditLog
from guardia.config import Settings
from guardia.graph import NOS, Deps, analisar
from guardia.llm.parecer import MockParecerWriter
from guardia.llm.relato import MockRelatoAnalyzer
from guardia.ml.predictor import RiskPredictor, Vitals
from guardia.rag.store import Retriever, ingest
from guardia.safety.guardrails import AVISO
from tests.rag.helpers import HashEmbeddings, make_pdf

ALTO = Vitals(idade=35, pa_sistolica=150, pa_diastolica=98, glicemia_mmol=14,
              temperatura_c=36.8, freq_cardiaca=80)
BAIXO = Vitals(idade=28, pa_sistolica=105, pa_diastolica=70, glicemia_mmol=7,
               temperatura_c=36.8, freq_cardiaca=76)


@pytest.fixture
def deps(tmp_path, artifact):
    kb = tmp_path / "kb"
    kb.mkdir()
    make_pdf(kb / "manual.pdf", ["Gestante com hipertensao deve ser encaminhada ao pre-natal de alto risco."])
    make_pdf(kb / "lei.pdf", ["Mulher em situacao de violencia domestica tem direito a medida protetiva."])
    (kb / "FONTES.md").write_text(
        "| arquivo | título | contexto | órgão | url |\n|---|---|---|---|---|\n"
        "| manual.pdf | Manual | saude | MS | x |\n| lei.pdf | Lei | seguranca | CN | x |\n")
    s = Settings(_env_file=None, llm_backend="mock", kb_dir=kb, chroma_dir=tmp_path / "chroma",
                 audit_path=tmp_path / "audit" / "audit.jsonl", model_path=artifact)
    ingest(kb, s, embeddings=HashEmbeddings())
    return Deps(predictor=RiskPredictor.load(artifact, 0.35), analyzer=MockRelatoAnalyzer(),
                retriever=Retriever(s, embeddings=HashEmbeddings()), writer=MockParecerWriter(),
                audit=AuditLog(s.audit_path), settings=s)


def test_trace_has_all_nodes(deps):
    st = analisar(ALTO, "Ele me empurrou e grita comigo todo dia.", deps)
    assert [t["no"] for t in st["trace"]] == NOS
    assert NOS[:4] == ["anonimizar", "prever_risco", "checar_anomalia", "explicar"]
    assert all(t["ms"] >= 0 for t in st["trace"])
    assert st["analise_id"]


def test_empty_relato_skips_analysis(deps):
    st = analisar(BAIXO, "   ", deps)
    nos = [t["no"] for t in st["trace"]]
    assert "analisar_relato" not in nos and len(nos) == 8
    assert st.get("analise") is None
    assert st["parecer"].startswith("Sem relato informado.")


def test_priority_on_grave_indicator(deps):
    st = analisar(BAIXO, "Na semana passada ele tentou me enforcar na cozinha.", deps)
    assert st["predicao"].classe != "high risk"
    assert st["prioridade"] is True


def test_priority_on_high_risk_without_relato(deps):
    assert analisar(ALTO, "", deps)["prioridade"] is True


def test_pii_never_reaches_llm_or_audit(deps):
    relato = "Meu CPF é 123.456.789-00, liga no (11) 98765-4321. Meu marido Carlos me ameaçou."
    analisar(BAIXO, relato, deps)
    audit_txt = deps.settings.audit_path.read_text()
    for dado in ["123.456.789-00", "98765-4321", "Carlos"]:
        assert dado not in deps.analyzer.ultimo_prompt
        assert dado not in deps.writer.ultimo_prompt
        assert dado not in audit_txt


class BrokenWriter(MockParecerWriter):
    def escrever(self, ctx):
        raise RuntimeError("API fora do ar")


def test_llm_failure_degrades(deps):
    deps.writer = BrokenWriter()
    st = analisar(ALTO, "Ele me ameaçou.", deps)
    assert "LLM indisponível" in st["parecer"]
    assert any("API fora do ar" in e for e in st["erros"])
    assert st["predicao"].classe == "high risk"
    assert st["parecer"].endswith(AVISO)


def test_empty_kb_is_flagged(deps, tmp_path):
    deps.retriever = Retriever(Settings(_env_file=None, chroma_dir=tmp_path / "vazio"),
                               embeddings=HashEmbeddings())
    st = analisar(ALTO, "", deps)
    assert "Base de protocolos não carregada." in st["parecer"]
    assert st["trechos"] == []


def test_parecer_ends_with_aviso_and_audit_has_suggestion(deps):
    st = analisar(ALTO, "Ele bebe muito e me empurrou.", deps)
    assert st["parecer"].endswith(AVISO)
    ev = deps.audit.listar()[-1]
    assert ev["id"] == st["analise_id"]
    assert ev["classe_sugerida"] == st["predicao"].classe
    assert set(ev["indicadores_sugeridos"]) == {i.codigo for i in st["analise"].indicadores}
    assert "anthropic_api_key" not in str(ev["config"]).replace("anthropic_api_key_definida", "")


def test_violence_relato_retrieves_from_both_contexts(deps):
    st = analisar(ALTO, "Ele me empurrou e me ameaçou ontem.", deps)
    arquivos = {t.arquivo for t in st["trechos"]}
    assert arquivos == {"manual.pdf", "lei.pdf"}


def test_no_relato_retrieves_only_health(deps):
    st = analisar(ALTO, "", deps)
    assert {t.arquivo for t in st["trechos"]} == {"manual.pdf"}


def test_missing_api_key_degrades_instead_of_crashing(deps, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from guardia.llm.factory import build_components
    s = Settings(_env_file=None, llm_backend="claude", anthropic_api_key=None)
    deps.analyzer, deps.writer = build_components(s)
    st = analisar(ALTO, "Ele me ameaçou.", deps)
    assert "LLM indisponível" in st["parecer"]
    assert any("ANTHROPIC_API_KEY" in e for e in st["erros"])
    assert st["predicao"].classe == "high risk"


EXTREMO = Vitals(idade=34, pa_sistolica=240, pa_diastolica=150, glicemia_mmol=14,
                 temperatura_c=36.9, freq_cardiaca=190)


def test_anomalia_no_estado_e_auditoria(deps, synthetic_df):
    from guardia.ml.anomaly import AnomalyDetector
    deps.anomalia = AnomalyDetector.treinar(synthetic_df)
    st = analisar(EXTREMO, "", deps)
    assert st["anomalia"].alerta is True
    ev = deps.audit.listar()[-1]
    assert ev["anomalia"]["alerta"] is True
    assert "fora do padrão dos dados de treino" in st["parecer"]


def test_sem_detector_analise_segue(deps):
    st = analisar(ALTO, "", deps)
    assert st["anomalia"] is None
    assert st["erros"] == []
    item = next(t for t in st["trace"] if t["no"] == "checar_anomalia")
    assert "não treinado" in item["saida_resumo"]


def test_anonimizar_usa_azure_e_registra_falha(deps):
    import httpx
    from guardia.safety.pii_azure import AzurePII
    deps.pii = AzurePII("https://x.cognitiveservices.azure.com/", "k",
                        transport=httpx.MockTransport(lambda req: httpx.Response(401)))
    st = analisar(BAIXO, "Meu marido Carlos me ameaçou.", deps)
    assert any(e.startswith("anonimizar: Azure indisponível") for e in st["erros"])
    assert "Carlos" not in st["relato_anon"]
    item = next(t for t in st["trace"] if t["no"] == "anonimizar")
    assert "regras" in item["saida_resumo"]


def test_falha_na_anomalia_nao_derruba_a_analise(deps):
    class Quebrado:
        def avaliar(self, v):
            raise ValueError("versão do sklearn incompatível")
    deps.anomalia = Quebrado()
    st = analisar(ALTO, "", deps)
    assert st["anomalia"] is None
    assert any(e.startswith("checar_anomalia:") for e in st["erros"])
    assert st["predicao"].classe == "high risk" and st["analise_id"]
