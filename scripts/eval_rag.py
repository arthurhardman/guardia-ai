"""Avalia a recuperação: o documento certo aparece entre os k primeiros trechos?

Uso: python scripts/eval_rag.py
Saída: results/eval_rag.json
"""
import json
from pathlib import Path

from guardia.config import get_settings
from guardia.evaluation import hit_at_k
from guardia.rag.store import Retriever

K = 5


def main() -> None:
    s = get_settings()
    r = Retriever(s)
    qs = [json.loads(l) for l in Path("data/synthetic/perguntas_rag.jsonl").read_text(encoding="utf-8").splitlines() if l]
    esperado = [q["arquivo_esperado"] for q in qs]
    res = {"k": K, "n": len(qs)}
    for modo in ("sem_filtro", "com_filtro_contexto"):
        rankings, det = [], []
        for q in qs:
            ts = r.buscar(q["pergunta"], k=K, contexto=q["contexto"] if modo != "sem_filtro" else None)
            rankings.append([t.arquivo for t in ts])
            det.append({"pergunta": q["pergunta"], "esperado": q["arquivo_esperado"],
                        "top": [f"{t.arquivo}:p{t.pagina}:{t.score:.2f}" for t in ts]})
        res[modo] = {f"hit@{k}": hit_at_k(rankings, esperado, k) for k in (1, 3, K)} | {"detalhes": det}
        print(f"{modo:<22} " + " | ".join(f"hit@{k} {res[modo][f'hit@{k}']:.2f}" for k in (1, 3, K)))
    Path("results/eval_rag.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
