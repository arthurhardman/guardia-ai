from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app"

pytestmark = pytest.mark.skipif(not Path("models/risk_model.joblib").exists(),
                                reason="modelo real não treinado")


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setenv("GUARDIA_LLM_BACKEND", "mock")
    monkeypatch.setenv("GUARDIA_AUDIT_PATH", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("GUARDIA_CHROMA_DIR", str(tmp_path / "chroma"))  # índice vazio


def _preencher_alto(at):
    vals = {"Idade": 35, "PA sistólica (mmHg)": 158, "PA diastólica (mmHg)": 104,
            "Glicemia (mmol/L)": 12.0, "Temperatura (°C)": 36.9, "Frequência cardíaca (bpm)": 90}
    for ni in at.number_input:
        if ni.label in vals:
            ni.set_value(vals[ni.label])
    at.text_area(key="relato").input("Ele me empurrou e disse que vai me matar.")


def test_analysis_journey():
    at = AppTest.from_file(str(APP / "Atendimento.py"), default_timeout=120).run()
    assert not at.exception
    assert any("Não é diagnóstico" in w.value for w in at.warning)
    _preencher_alto(at)
    at.button(key="analisar").click().run()
    assert not at.exception
    texto = " ".join(m.value for m in at.markdown)
    assert "high risk" in texto
    assert "AMEACA_MORTE" in texto
    # decisão humana
    at.text_area(key="justificativa").input("Confirmo pela PA elevada e pelo relato.")
    at.text_input(key="profissional").input("Enf. Teste")
    at.button(key="salvar_decisao").click().run()
    assert not at.exception
    assert any("Decisão registrada" in s.value for s in at.success)


def test_invalid_vitals_show_portuguese_error():
    at = AppTest.from_file(str(APP / "Atendimento.py"), default_timeout=120).run()
    for ni in at.number_input:
        if ni.label.startswith("PA diastólica"):
            ni.set_value(150)
        if ni.label.startswith("PA sistólica"):
            ni.set_value(120)
    at.button(key="analisar").click().run()
    assert any("menor que" in e.value for e in at.error)


@pytest.mark.parametrize("pagina", ["1_Pergunte_aos_protocolos", "2_Auditoria", "3_Bastidores"])
def test_pages_load(pagina):
    at = AppTest.from_file(str(APP / "pages" / f"{pagina}.py"), default_timeout=120).run()
    assert not at.exception


def test_loading_example_fills_relato():
    at = AppTest.from_file(str(APP / "Atendimento.py"), default_timeout=120).run()
    at.selectbox[0].select("caso_alto_risco").run()
    assert "companheiro" in at.text_area(key="relato").value
    at.button(key="analisar").click().run()
    texto = " ".join(m.value for m in at.markdown)
    assert "AGRESSAO_FISICA" in texto
