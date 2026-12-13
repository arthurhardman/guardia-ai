"""Avalia a extração de indicadores FONAR nos 30 relatos sintéticos rotulados.

Uso: python scripts/eval_fonar.py          (usa GUARDIA_LLM_BACKEND)
Saída: results/eval_fonar_<backend>.json
"""
import json
import time
from pathlib import Path

from guardia.config import get_settings
from guardia.evaluation import prf_indicadores
from guardia.llm.factory import build_components
from guardia.safety.pii_azure import anonimizar_relato, build_pii
from guardia.safety.fonar import FONAR_INDICADORES


def main() -> None:
    s = get_settings()
    analyzer, _ = build_components(s)
    pii = build_pii(s)  # GUARDIA_PII_BACKEND=azure avalia com a anonimização do Azure
    casos = [json.loads(l) for l in Path("data/synthetic/relatos.jsonl").read_text(encoding="utf-8").splitlines() if l]
    esperado, previsto, detalhes = [], [], []
    t0 = time.perf_counter()
    for c in casos:
        anon, _ = anonimizar_relato(c["relato"], pii)
        a = analyzer.analisar(anon.texto)
        prev = {i.codigo for i in a.indicadores}
        esperado.append(set(c["indicadores_esperados"]))
        previsto.append(prev)
        detalhes.append({"id": c["id"], "categoria": c["categoria"], "esperado": sorted(esperado[-1]),
                         "previsto": sorted(prev), "faltou": sorted(esperado[-1] - prev),
                         "sobrou": sorted(prev - esperado[-1])})
    graves = {i.codigo for i in FONAR_INDICADORES if i.grave}
    res = {"backend": s.llm_backend, "modelo": s.llm_model if s.llm_backend == "claude" else s.llm_backend,
           "n": len(casos), "segundos": round(time.perf_counter() - t0, 1),
           **prf_indicadores(esperado, previsto, graves), "casos": detalhes}
    out = Path(f"results/eval_fonar_{s.llm_backend}.json")
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    m = res["micro"]
    print(f"[{s.llm_backend}] precision {m['precision']:.2f} | recall {m['recall']:.2f} | F1 {m['f1']:.2f} | "
          f"recall graves {res['recall_graves']:.2f} | alarmes em casos sem violência: "
          f"{res['casos_sem_violencia_com_alarme']}  →  {out}")


if __name__ == "__main__":
    main()
