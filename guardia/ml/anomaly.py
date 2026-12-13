"""Sinais vitais fora do padrão dos dados de treino.

Dois sinais, porque um só não basta:
- `fora_da_faixa`: cada valor abaixo do mínimo ou acima do máximo visto no treino.
  O Isolation Forest NÃO pega isso: os cortes aleatórios só acontecem dentro da faixa
  vista, então PA 240 é tratada como se fosse a PA máxima do treino (160).
- `anomalo`: o Isolation Forest acha a COMBINAÇÃO atípica (ex.: idade, PA e glicemia
  que nunca aparecem juntas), mesmo com cada valor dentro da faixa.

Não é alerta clínico: diz quando o modelo de risco está fora do que conhece.
"""
import logging
from pathlib import Path

import joblib
import pandas as pd
from pydantic import BaseModel, computed_field
from sklearn.ensemble import IsolationForest

from guardia.ml.data import FEATURES
from guardia.ml.predictor import ROTULOS, Vitals

UNIDADES = {"Age": "anos", "SystolicBP": "mmHg", "DiastolicBP": "mmHg", "BS": "mmol/L",
            "BodyTemp": "°C", "HeartRate": "bpm"}


def _f_para_c(f: float) -> float:
    return round((f - 32) * 5 / 9, 1)


class ForaDaFaixa(BaseModel):
    rotulo: str
    valor: float
    minimo: float
    maximo: float
    unidade: str


class AnomaliaResult(BaseModel):
    anomalo: bool  # combinação atípica (Isolation Forest)
    score: float  # decision_function: quanto mais negativo, mais atípico
    fora_da_faixa: list[ForaDaFaixa]

    @computed_field
    @property
    def alerta(self) -> bool:
        return self.anomalo or bool(self.fora_da_faixa)


class AnomalyDetector:
    def __init__(self, modelo: IsolationForest, faixas: dict[str, tuple[float, float]]):
        self.modelo = modelo
        self.faixas = faixas  # nas unidades do dataset (temperatura em °F)

    @classmethod
    def treinar(cls, df: pd.DataFrame) -> "AnomalyDetector":
        X = df[FEATURES]
        modelo = IsolationForest(n_estimators=300, contamination=0.02, random_state=42).fit(X)
        faixas = {f: (float(X[f].min()), float(X[f].max())) for f in FEATURES}
        return cls(modelo, faixas)

    def salvar(self, path: Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: Path) -> "AnomalyDetector":
        return joblib.load(path)

    def avaliar(self, v: Vitals) -> AnomaliaResult:
        feats = v.to_features()
        X = pd.DataFrame([feats], columns=FEATURES)
        fora = []
        for f in FEATURES:
            lo, hi = self.faixas[f]
            x = feats[f]
            if x < lo or x > hi:  # o próprio limite conta como "visto no treino"
                if f == "BodyTemp":
                    x, lo, hi = v.temperatura_c, _f_para_c(lo), _f_para_c(hi)
                fora.append(ForaDaFaixa(rotulo=ROTULOS[f], valor=float(x), minimo=lo, maximo=hi,
                                        unidade=UNIDADES[f]))
        return AnomaliaResult(anomalo=bool(self.modelo.predict(X)[0] == -1),
                              score=round(float(self.modelo.decision_function(X)[0]), 3),
                              fora_da_faixa=fora)


def carregar_detector(path: Path) -> AnomalyDetector | None:
    """Carrega o artefato; ausente ou ilegível (ex.: outra versão do scikit-learn) → None.
    O sinal é um extra: a falta dele nunca pode impedir a API de subir."""
    if not Path(path).exists():
        return None
    try:
        return AnomalyDetector.load(path)
    except Exception as e:
        logging.getLogger(__name__).warning("detector de anomalia ignorado (%s): %s", path, e)
        return None
