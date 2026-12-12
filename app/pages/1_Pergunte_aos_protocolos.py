import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from state import aviso, get_deps  # noqa: E402
from guardia.safety.guardrails import sanitize_output  # noqa: E402

st.set_page_config(page_title="Guardiã AI — Protocolos", page_icon="📚", layout="wide")
st.title("📚 Pergunte aos protocolos")
aviso()
deps = get_deps()
if deps.retriever.vazio():
    st.error("Base de protocolos não carregada. Rode `python scripts/ingest.py`.")
contexto = st.radio("Buscar em", ["todos", "saude", "seguranca"], horizontal=True)
pergunta = st.text_input("Pergunta", placeholder="Ex.: quando encaminhar gestante hipertensa ao alto risco?")
if st.button("Perguntar", type="primary") and pergunta.strip():
    trechos = deps.retriever.buscar(pergunta, contexto=None if contexto == "todos" else contexto)
    try:
        resposta = sanitize_output(deps.writer.responder(pergunta, trechos)).texto
    except Exception as e:
        resposta = f"LLM indisponível ({e}). Veja os trechos abaixo."
    st.markdown(resposta)
    st.subheader("Trechos usados")
    for t in trechos:
        st.markdown(f"**{t.citacao()}** · similaridade {t.score:.2f}\n\n{t.texto}")
        st.divider()
