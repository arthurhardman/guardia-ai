"""Preditor de risco materno: valida os sinais vitais, prevê e explica (SHAP)."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from pydantic import BaseModel, field_validator, model_validator

from guardia.ml.data import CLASSES, FEATURES, HIGH

# Faixas fisiológicas aceitas na entrada (fora disso é erro de digitação).
FAIXAS = {
    "idade": (10, 60),
    "pa_sistolica": (60, 250),
    "pa_diastolica": (30, 160),
    "glicemia_mmol": (2, 25),
    "temperatura_c": (34, 42),
    "freq_cardiaca": (30, 200),
}
ROTULOS = {  # nome amigável de cada feature do modelo
    "Age": "Idade", "SystolicBP": "PA sistólica", "DiastolicBP": "PA diastólica",
    "BS": "Glicemia", "BodyTemp": "Temperatura", "HeartRate": "Frequência cardíaca",
}


class Vitals(BaseModel):
    idade: int
    pa_sistolica: int
    pa_diastolica: int
    glicemia_mmol: float
    temperatura_c: float
    freq_cardiaca: int

    @field_validator(*FAIXAS)
    @classmethod
    def _faixa(cls, v, info):
        lo, hi = FAIXAS[info.field_name]
        if not lo <= v <= hi:
            raise ValueError(f"{info.field_name} deve estar entre {lo} e {hi} (recebido {v})")
        return v

    @model_validator(mode="after")
    def _pressao(self):
        if self.pa_diastolica >= self.pa_sistolica:
            raise ValueError("pa_diastolica deve ser menor que pa_sistolica")
        return self

    def to_features(self) -> dict:
        return {
            "Age": self.idade,
            "SystolicBP": self.pa_sistolica,
            "DiastolicBP": self.pa_diastolica,
            "BS": self.glicemia_mmol,
            "BodyTemp": round(self.temperatura_c * 9 / 5 + 32, 2),  # dataset em °F
            "HeartRate": self.freq_cardiaca,
        }


class Fator(BaseModel):
    feature: str
    rotulo: str
    valor: float
    contribuicao: float  # SHAP para a classe prevista (+ empurra para ela)


class RiskPrediction(BaseModel):
    classe: str
    probabilidades: dict[str, float]
    limiar_alto: float
    fatores: list[Fator]
    model_name: str


class RiskPredictor:
    def __init__(self, pipeline, model_name: str, threshold: float):
        self.pipeline = pipeline
        self.model_name = model_name
        self.threshold = threshold
        clf = pipeline.named_steps["clf"]
        self._linear = "scaler" in pipeline.named_steps
        self._explainer = None if self._linear else shap.TreeExplainer(clf)

    @classmethod
    def load(cls, path: Path, threshold: float) -> "RiskPredictor":
        path = Path(path)
        meta = json.loads((path.parent / "metadata.json").read_text())
        return cls(joblib.load(path), meta["model_name"], threshold)

    def predict(self, v: Vitals) -> RiskPrediction:
        X = pd.DataFrame([v.to_features()], columns=FEATURES)
        proba = self.pipeline.predict_proba(X)[0]
        # Regra do limiar: alto risco "ganha" se P(high) >= limiar.
        idx = HIGH if proba[HIGH] >= self.threshold else int(np.argmax(proba[:HIGH]))
        contrib = self._shap(X, idx)
        fatores = sorted(
            (Fator(feature=f, rotulo=ROTULOS[f], valor=float(X.iloc[0][f]),
                   contribuicao=float(c)) for f, c in zip(FEATURES, contrib)),
            key=lambda f: abs(f.contribuicao), reverse=True)[:6]
        return RiskPrediction(
            classe=CLASSES[idx],
            probabilidades={c: float(p) for c, p in zip(CLASSES, proba)},
            limiar_alto=self.threshold, fatores=fatores, model_name=self.model_name)

    def _shap(self, X: pd.DataFrame, idx: int) -> np.ndarray:
        if self._linear:
            # SHAP linear com features padronizadas: coef * (x - média), média = 0.
            scaler, clf = self.pipeline.named_steps["scaler"], self.pipeline.named_steps["clf"]
            return clf.coef_[idx] * scaler.transform(X)[0]
        sv = self._explainer.shap_values(X)
        sv = np.asarray(sv)
        if sv.ndim == 3 and sv.shape[0] == len(CLASSES):  # formato antigo: (classes, n, features)
            return sv[idx, 0]
        return sv[0, :, idx]  # formato novo: (n, features, classes)
