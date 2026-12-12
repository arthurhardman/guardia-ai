import json
from pathlib import Path

from guardia.safety.fonar import codigos_validos

SYN = Path("data/synthetic")


def _jsonl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_relatos_labels_valid_and_balanced():
    rel = _jsonl(SYN / "relatos.jsonl")
    assert len(rel) >= 30
    assert len({r["id"] for r in rel}) == len(rel)
    validos = codigos_validos()
    for r in rel:
        assert set(r["indicadores_esperados"]) <= validos, r["id"]
    cats = [r["categoria"] for r in rel]
    for c in ("sem_violencia", "ambiguo", "grave"):
        assert cats.count(c) >= 8


def test_rag_questions_point_to_existing_files():
    qs = _jsonl(SYN / "perguntas_rag.jsonl")
    assert len(qs) >= 15
    kb = Path("data/kb")
    fontes = (kb / "FONTES.md").read_text(encoding="utf-8")
    for q in qs:
        assert q["arquivo_esperado"] in fontes, q["pergunta"]
