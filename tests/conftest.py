import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def synthetic_df() -> pd.DataFrame:
    """60 gestantes sintéticas, 20 por classe, com sinais separáveis."""
    rng = np.random.default_rng(0)
    rows = []
    for label, (sbp, dbp, bs) in {
        "low risk": (105, 70, 7),
        "mid risk": (125, 82, 9),
        "high risk": (150, 98, 14),
    }.items():
        for _ in range(20):
            rows.append({
                "Age": int(rng.integers(18, 40)),
                "SystolicBP": int(sbp + rng.integers(-6, 7)),
                "DiastolicBP": int(dbp + rng.integers(-4, 5)),
                "BS": round(bs + rng.normal(0, 0.8), 1),
                "BodyTemp": 98.0,
                "HeartRate": int(rng.integers(65, 90)),
                "RiskLevel": label,
            })
    return pd.DataFrame(rows)


@pytest.fixture
def artifact(tmp_path, synthetic_df):
    from guardia.ml.data import DedupReport
    from guardia.ml.train import save_artifact, train_and_select
    p = tmp_path / "model" / "risk_model.joblib"
    save_artifact(train_and_select(synthetic_df), DedupReport(60, 60), p)
    return p
