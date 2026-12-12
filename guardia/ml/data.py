"""Carga e preparação do dataset Maternal Health Risk (UCI 863)."""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

FEATURES = ["Age", "SystolicBP", "DiastolicBP", "BS", "BodyTemp", "HeartRate"]
CLASSES = ["low risk", "mid risk", "high risk"]  # índice 2 = alto risco
HIGH = CLASSES.index("high risk")


@dataclass
class DedupReport:
    n_raw: int
    n_unique: int
    n_invalid: int = 0


def load_dataset(path: Path) -> tuple[pd.DataFrame, DedupReport]:
    """Lê o CSV, remove duplicatas exatas e linhas fisiologicamente impossíveis.

    As duplicatas saem ANTES de qualquer divisão treino/teste: se a mesma linha
    caísse nos dois lados, o teste mediria memória, não generalização.
    """
    raw = pd.read_csv(path)
    n_raw = len(raw)
    df = raw.drop_duplicates().reset_index(drop=True)
    n_unique = len(df)
    valid = df["HeartRate"] >= 30  # ex.: 7 bpm é erro de digitação
    df = df[valid].reset_index(drop=True)
    return df, DedupReport(n_raw=n_raw, n_unique=n_unique, n_invalid=int((~valid).sum()))


def split(df: pd.DataFrame, test_size: float = 0.2, seed: int = 42):
    """Divisão estratificada. y vem codificado: 0=low, 1=mid, 2=high."""
    X = df[FEATURES]
    y = df["RiskLevel"].map(CLASSES.index)
    return train_test_split(X, y, test_size=test_size, stratify=y, random_state=seed)
