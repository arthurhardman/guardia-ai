from pathlib import Path

import pytest

from guardia.ml.anomaly import AnomalyDetector
from guardia.ml.predictor import Vitals

CSV = Path("data/raw/maternal_health_risk.csv")


@pytest.fixture(scope="module")
def real_detector():
    if not CSV.exists():
        pytest.skip("dataset real ausente (rode scripts/download_data.py)")
    from guardia.ml.data import load_dataset
    df, _ = load_dataset(CSV)
    return AnomalyDetector.treinar(df)


def test_caso_extremo_e_alerta(real_detector):
    r = real_detector.avaliar(Vitals(idade=34, pa_sistolica=240, pa_diastolica=150, glicemia_mmol=14,
                                     temperatura_c=36.9, freq_cardiaca=190))
    assert r.alerta is True
    assert {f.rotulo for f in r.fora_da_faixa} >= {"PA sistólica", "PA diastólica", "Frequência cardíaca"}


def test_caso_mediano_sem_alerta(real_detector):
    r = real_detector.avaliar(Vitals(idade=26, pa_sistolica=120, pa_diastolica=80, glicemia_mmol=7.5,
                                     temperatura_c=36.7, freq_cardiaca=76))
    assert r.alerta is False
    assert r.fora_da_faixa == []


def test_limite_exato_nao_e_fora_da_faixa(synthetic_df):
    det = AnomalyDetector.treinar(synthetic_df)
    sbp_max = int(synthetic_df["SystolicBP"].max())
    r = det.avaliar(Vitals(idade=30, pa_sistolica=sbp_max, pa_diastolica=90, glicemia_mmol=10,
                           temperatura_c=36.7, freq_cardiaca=75))
    assert "PA sistólica" not in {f.rotulo for f in r.fora_da_faixa}


def test_temperatura_em_celsius(synthetic_df):
    det = AnomalyDetector.treinar(synthetic_df)  # BodyTemp = 98.0 °F (36.7 °C) em todas as linhas
    r = det.avaliar(Vitals(idade=30, pa_sistolica=110, pa_diastolica=70, glicemia_mmol=7,
                           temperatura_c=34.5, freq_cardiaca=75))
    temp = next(f for f in r.fora_da_faixa if f.rotulo == "Temperatura")
    assert temp.unidade == "°C"
    assert temp.valor == 34.5
    assert temp.minimo == 36.7


def test_salvar_e_carregar(tmp_path, synthetic_df):
    det = AnomalyDetector.treinar(synthetic_df)
    v = Vitals(idade=30, pa_sistolica=200, pa_diastolica=120, glicemia_mmol=20, temperatura_c=39, freq_cardiaca=150)
    p = tmp_path / "anomaly.joblib"
    det.salvar(p)
    assert AnomalyDetector.load(p).avaliar(v) == det.avaliar(v)


def test_artefato_corrompido_ou_ausente_vira_none(tmp_path):
    from guardia.ml.anomaly import carregar_detector
    ruim = tmp_path / "anomaly.joblib"
    ruim.write_bytes(b"isto nao e um joblib")
    assert carregar_detector(ruim) is None
    assert carregar_detector(tmp_path / "nao_existe.joblib") is None
