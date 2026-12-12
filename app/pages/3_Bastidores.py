import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from state import get_deps, settings, ultima  # noqa: E402
from guardia.graph import build_graph  # noqa: E402

st.set_page_config(page_title="Guardiã AI — Bastidores", page_icon="⚙️", layout="wide")
st.title("⚙️ Bastidores")
st.caption("O que acontece por trás de uma análise: o grafo, cada etapa, os prompts e a configuração.")
deps = get_deps()

st.subheader("O grafo (LangGraph)")
g = build_graph(deps).get_graph()
dot = ["digraph G { rankdir=TB; node [shape=box, style=rounded];"]
for e in g.edges:
    estilo = ' [style=dashed, label="sem relato"]' if (e.source, e.target) == ("explicar", "buscar_protocolos") else ""
    dot.append(f'"{e.source}" -> "{e.target}"{estilo};')
dot.append("}")
st.graphviz_chart("\n".join(dot))
with st.expander("Mermaid (gerado pelo LangGraph)"):
    st.code(g.draw_mermaid(), language="text")

res = ultima()
st.subheader("Última análise, etapa por etapa")
if not res:
    st.info("Rode uma análise na tela **Atendimento** para ver o trace aqui.")
else:
    st.dataframe(pd.DataFrame(res["trace"]), hide_index=True, use_container_width=True)
    st.caption(f"Tempo total: {sum(t['ms'] for t in res['trace']):.0f} ms · análise {res['analise_id']}")
    st.markdown(f"**Consulta enviada ao RAG:** `{res.get('consulta_rag', '')}`")
    st.dataframe(pd.DataFrame([{"fonte": t.citacao(), "contexto score": round(t.score, 3), "início": t.texto[:120]}
                               for t in res["trechos"]]), hide_index=True, use_container_width=True)
    with st.expander("Relato anonimizado (o que a LLM recebeu)"):
        st.code(res["relato_anon"] or "(vazio)", language="text")
    with st.expander("Prompt do analisador de relato"):
        st.code(getattr(deps.analyzer, "ultimo_prompt", "") or "(não executado)", language="text")
    with st.expander("Prompt do redator do parecer"):
        st.code(getattr(deps.writer, "ultimo_prompt", "") or "(não executado)", language="text")
    if res.get("guardrail_removidos"):
        st.warning("Frases removidas pelo guardrail: " + " | ".join(res["guardrail_removidos"]))

st.subheader("Configuração em uso (sem segredos)")
st.json(settings().public_dict())
st.caption("Vem de `guardia/config.py`: variáveis de ambiente → `.env` → valores padrão.")
meta = Path(settings().model_path).parent / "metadata.json"
if meta.exists():
    st.subheader("Modelo de ML carregado")
    m = json.loads(meta.read_text())
    st.json({k: m[k] for k in ["model_name", "trained_at", "n_raw", "n_unique", "n_invalid", "recall_high_test"]})
