import pandas as pd

from guardia.ml.data import load_dataset, split


def test_dedup_removes_exact_duplicates(tmp_path, synthetic_df):
    df = synthetic_df.head(3)
    df = pd.concat([df, df.head(1)])  # 4 linhas, 2 idênticas
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    out, rep = load_dataset(p)
    assert rep.n_raw == 4
    assert rep.n_unique == 3
    assert len(out) == 3


def test_implausible_heart_rate_removed(tmp_path, synthetic_df):
    df = synthetic_df.copy()
    df.loc[0, "HeartRate"] = 7
    p = tmp_path / "d.csv"
    df.to_csv(p, index=False)
    out, rep = load_dataset(p)
    assert rep.n_invalid == 1
    assert (out["HeartRate"] >= 30).all()


def test_split_has_no_overlap(synthetic_df):
    X_tr, X_te, y_tr, y_te = split(synthetic_df)
    assert len(X_te) == 12
    assert X_tr.merge(X_te, how="inner").empty
    assert set(y_te) == {0, 1, 2}
