import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from state import CLASSE_PT, get_deps  # noqa: E402

st.set_page_config(page_title="Guardiã AI — Auditoria", page_icon="🧾", layout="wide")
st.title("🧾 Auditoria")
audit = get_deps().audit
st.caption(f"Arquivo: `{audit.path}` — um JSON por linha, só acrescenta.")
evs = audit.listar()
analises = [e for e in evs if e["tipo"] == "analise"]
decisoes = {e["analise_id"]: e for e in evs if e["tipo"] == "decisao"}

c = st.columns(3)
c[0].metric("Análises", len(analises))
c[1].metric("Com decisão humana", len(decisoes))
c[2].metric("Taxa de correção humana", f"{audit.taxa_correcao():.0%}",
            help="Decisões em que a profissional mudou a classe, os indicadores ou descartou a análise.")
if not analises:
    st.info("Nenhuma análise registrada ainda.")
    st.stop()

linhas = []
for a in reversed(analises):
    d = decisoes.get(a["id"])
    linhas.append({"quando": a["ts"][:19].replace("T", " "), "id": a["id"][:8],
                   "sugestão IA": CLASSE_PT.get(a["classe_sugerida"], a["classe_sugerida"]),
                   "indicadores IA": ", ".join(a["indicadores_sugeridos"]),
                   "prioridade": "🚩" if a.get("prioridade") else "",
                   "decisão": (d["acao"] if d else "— pendente"),
                   "classe final": CLASSE_PT.get(d["classe_final"], "") if d else "",
                   "profissional": d["profissional"] if d else ""})
st.dataframe(pd.DataFrame(linhas), hide_index=True, use_container_width=True)

ids = [a["id"] for a in reversed(analises)]
sel = st.selectbox("Ver registro completo", ids, format_func=lambda i: i[:8])
a = next(x for x in analises if x["id"] == sel)
st.json(a, expanded=False)
if sel in decisoes:
    st.json(decisoes[sel], expanded=True)
