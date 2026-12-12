"""Treino, comparação e escolha do modelo de risco materno."""
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score, recall_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from guardia.ml.data import CLASSES, FEATURES, HIGH, DedupReport, split


def candidate_models(seed: int = 42) -> dict:
    return {
        "LogisticRegression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, random_state=seed)),
        ]),
        "RandomForest": Pipeline([
            ("clf", RandomForestClassifier(n_estimators=300, class_weight="balanced",
                                           min_samples_leaf=2, random_state=seed)),
        ]),
        "XGBoost": Pipeline([
            ("clf", XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.05,
                                  objective="multi:softprob", eval_metric="mlogloss",
                                  random_state=seed)),
        ]),
    }


def _fit(pipe: Pipeline, X, y) -> Pipeline:
    # Peso de amostra balanceado (XGBoost não tem class_weight).
    pipe.fit(X, y, clf__sample_weight=compute_sample_weight("balanced", y))
    return pipe


@dataclass
class TrainResult:
    best_name: str
    pipeline: Pipeline
    cv_table: pd.DataFrame
    test_report: dict
    confusion: list[list[int]]


def train_and_select(df: pd.DataFrame, seed: int = 42) -> TrainResult:
    X_tr, X_te, y_tr, y_te = split(df, seed=seed)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    rows = []
    for name, pipe in candidate_models(seed).items():
        pred = cross_val_predict(pipe, X_tr, y_tr, cv=cv,
                                 params={"clf__sample_weight": compute_sample_weight("balanced", y_tr)})
        rows.append({
            "modelo": name,
            "recall_high": recall_score(y_tr, pred, labels=[HIGH], average="macro"),
            "f1_macro": f1_score(y_tr, pred, average="macro"),
            "accuracy": float(np.mean(pred == y_tr)),
        })
    cv_table = pd.DataFrame(rows)
    # Critério: maior recall de alto risco; empate → maior F1 macro.
    best_name = cv_table.sort_values(["recall_high", "f1_macro"], ascending=False).iloc[0]["modelo"]
    best = _fit(clone(candidate_models(seed)[best_name]), X_tr, y_tr)
    y_pred = best.predict(X_te)
    report = classification_report(y_te, y_pred, labels=[0, 1, 2], target_names=CLASSES,
                                   output_dict=True, zero_division=0)
    conf = confusion_matrix(y_te, y_pred, labels=[0, 1, 2]).tolist()
    return TrainResult(best_name, best, cv_table, report, conf)


def save_artifact(result: TrainResult, dedup: DedupReport, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(result.pipeline, out)
    meta = {
        "model_name": result.best_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "features": FEATURES,
        "classes": CLASSES,
        "n_raw": dedup.n_raw,
        "n_unique": dedup.n_unique,
        "n_invalid": dedup.n_invalid,
        "cv_table": result.cv_table.to_dict(orient="records"),
        "test_report": result.test_report,
        "confusion": result.confusion,
        "recall_high_test": result.test_report["high risk"]["recall"],
    }
    (out.parent / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
