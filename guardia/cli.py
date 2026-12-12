"""Roda um caso pela linha de comando — o mesmo grafo que a interface usa.

Uso: python -m guardia.cli examples/caso_alto_risco.json
"""
import json
import sys
from pathlib import Path

from guardia.config import get_settings
from guardia.graph import Deps, analisar
from guardia.ml.predictor import Vitals


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    caso = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    s = get_settings()
    st = analisar(Vitals(**caso["vitals"]), caso.get("relato", ""), Deps.from_settings(s))
    print(f"\nBackend LLM: {s.llm_backend}  |  Análise: {st['analise_id']}")
    print(f"Prioridade sugerida: {'SIM' if st['prioridade'] else 'não'}\n")
    print("=" * 72 + "\nPARECER\n" + "=" * 72)
    print(st["parecer"])
    print("\n" + "=" * 72 + "\nBASTIDORES (trace)\n" + "=" * 72)
    print(f"{'nó':<18} {'ms':>8}  saída")
    for t in st["trace"]:
        print(f"{t['no']:<18} {t['ms']:>8.1f}  {t['saida_resumo'][:90]}")
    if st.get("erros"):
        print("\nERROS:", *st["erros"], sep="\n- ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
