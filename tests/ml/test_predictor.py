from pathlib import Path

import pytest
from pydantic import ValidationError

from guardia.ml.data import DedupReport
from guardia.ml.predictor import RiskPredictor, Vitals
from guardia.ml.train import save_artifact, train_and_select

BASE = dict(idade=28, pa_sistolica=110, pa_diastolica=70, glicemia_mmol=7.0,
            temperatura_c=36.8, freq_cardiaca=76)


@pytest.fixture
def artifact(tmp_path, synthetic_df) -> Path:
    p = tmp_path / "risk_model.joblib"
    save_artifact(train_and_select(synthetic_df), DedupReport(60, 60), p)
    return p


def test_vitals_rejects_out_of_range():
    with pytest.raises(ValidationError) as e:
        Vitals(**{**BASE, "idade": 5})
    assert "idade" in str(e.value)
    assert "entre 10 e 60" in str(e.value)


@pytest.mark.parametrize("campo,valor", [("pa_sistolica", 0), ("freq_cardiaca", 400)])
def test_vitals_rejects_absurd_values(campo, valor):
    with pytest.raises(ValidationError):
        Vitals(**{**BASE, campo: valor})


def test_diastolic_must_be_below_systolic():
    with pytest.raises(ValidationError):
        Vitals(**{**BASE, "pa_sistolica": 90, "pa_diastolica": 100})


def test_celsius_converted():
    assert Vitals(**{**BASE, "temperatura_c": 37.0}).to_features()["BodyTemp"] == pytest.approx(98.6)


def test_threshold_forces_high(artifact):
    pred = RiskPredictor.load(artifact, threshold=0.0).predict(Vitals(**BASE))
    assert pred.classe == "high risk"


def test_low_case_is_not_high(artifact):
    pred = RiskPredictor.load(artifact, threshold=0.35).predict(Vitals(**BASE))
    assert pred.classe == "low risk"
    assert sum(pred.probabilidades.values()) == pytest.approx(1.0)


def test_factors_sorted_and_limited(artifact):
    pred = RiskPredictor.load(artifact, threshold=0.35).predict(
        Vitals(**{**BASE, "pa_sistolica": 150, "pa_diastolica": 98, "glicemia_mmol": 14}))
    assert 0 < len(pred.fatores) <= 6
    mags = [abs(f.contribuicao) for f in pred.fatores]
    assert mags == sorted(mags, reverse=True)


REAL = Path("models/risk_model.joblib")


@pytest.mark.skipif(not REAL.exists(), reason="artefato real não treinado")
def test_hypertensive_case_is_high():
    pred = RiskPredictor.load(REAL, threshold=0.35).predict(
        Vitals(idade=35, pa_sistolica=160, pa_diastolica=110, glicemia_mmol=12,
               temperatura_c=36.8, freq_cardiaca=80))
    assert pred.classe == "high risk"


@pytest.mark.parametrize("nome", ["LogisticRegression", "XGBoost"])
def test_shap_works_for_every_candidate(synthetic_df, nome):
    from guardia.ml.data import split
    from guardia.ml.train import _fit, candidate_models
    X_tr, _, y_tr, _ = split(synthetic_df)
    pipe = _fit(candidate_models()[nome], X_tr, y_tr)
    pred = RiskPredictor(pipe, nome, 0.35).predict(
        Vitals(**{**BASE, "pa_sistolica": 150, "pa_diastolica": 98, "glicemia_mmol": 14}))
    assert pred.classe == "high risk"
    top = pred.fatores[0].feature
    assert top in {"SystolicBP", "DiastolicBP", "BS"}
