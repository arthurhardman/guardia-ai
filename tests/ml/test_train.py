import json

from guardia.ml.data import DedupReport
from guardia.ml.train import save_artifact, train_and_select


def test_train_selects_by_recall_high(synthetic_df):
    r = train_and_select(synthetic_df)
    assert len(r.cv_table) == 3
    assert set(r.cv_table["modelo"]) == {"LogisticRegression", "RandomForest", "XGBoost"}
    best = r.cv_table.sort_values(["recall_high", "f1_macro"], ascending=False).iloc[0]
    assert r.best_name == best["modelo"]


def test_metadata_written(tmp_path, synthetic_df):
    r = train_and_select(synthetic_df)
    out = tmp_path / "m.joblib"
    save_artifact(r, DedupReport(n_raw=80, n_unique=60, n_invalid=0), out)
    meta = json.loads((tmp_path / "metadata.json").read_text())
    assert 0 <= meta["recall_high_test"] <= 1
    assert meta["n_unique"] < meta["n_raw"]
    assert meta["classes"] == ["low risk", "mid risk", "high risk"]
    assert out.exists()
