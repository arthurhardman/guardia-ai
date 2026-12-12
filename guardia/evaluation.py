"""Métricas de avaliação da extração de indicadores (LLM) e da recuperação (RAG)."""
from collections import defaultdict


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f, "tp": tp, "fp": fp, "fn": fn}


def prf_indicadores(esperado: list[set[str]], previsto: list[set[str]], graves: set[str]) -> dict:
    por = defaultdict(lambda: [0, 0, 0])
    for e, p in zip(esperado, previsto):
        for c in e & p:
            por[c][0] += 1
        for c in p - e:
            por[c][1] += 1
        for c in e - p:
            por[c][2] += 1
    tp, fp, fn = (sum(v[i] for v in por.values()) for i in range(3))
    g_tp = sum(por[c][0] for c in graves)
    g_fn = sum(por[c][2] for c in graves)
    return {
        "micro": _prf(tp, fp, fn),
        "por_codigo": {c: _prf(*v) for c, v in sorted(por.items())},
        # Falso negativo de indicador grave é o erro mais caro: medimos à parte.
        "recall_graves": g_tp / (g_tp + g_fn) if g_tp + g_fn else 0.0,
        "casos_sem_violencia_com_alarme": sum(1 for e, p in zip(esperado, previsto) if not e and p),
    }


def hit_at_k(rankings: list[list[str]], esperado: list[str], k: int) -> float:
    return sum(1 for r, e in zip(rankings, esperado) if e in r[:k]) / len(esperado)
