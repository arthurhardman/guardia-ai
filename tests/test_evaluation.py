import pytest

from guardia.evaluation import hit_at_k, prf_indicadores


def test_prf_micro_and_per_code():
    esperado = [{"A", "B"}, set(), {"C"}]
    previsto = [{"A"}, {"B"}, {"C", "D"}]
    r = prf_indicadores(esperado, previsto, graves={"C"})
    # TP=A,C (2) FP=B,D (2) FN=B (1)
    assert r["micro"]["precision"] == pytest.approx(0.5)
    assert r["micro"]["recall"] == pytest.approx(2 / 3)
    assert r["por_codigo"]["A"]["tp"] == 1
    assert r["recall_graves"] == 1.0
    assert r["casos_sem_violencia_com_alarme"] == 1


def test_hit_at_k():
    ranking = [["x", "y", "z"], ["y", "x"], ["z", "z"]]
    esperado = ["x", "x", "x"]
    assert hit_at_k(ranking, esperado, 1) == pytest.approx(1 / 3)
    assert hit_at_k(ranking, esperado, 2) == pytest.approx(2 / 3)
