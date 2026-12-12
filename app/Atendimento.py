"""Guardiã AI — tela de atendimento.  Rodar: streamlit run app/Atendimento.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from state import CLASSE_PT, RAIZ, aviso, get_deps, ultima  # noqa: E402
from guardia.audit import Decisao  # noqa: E402
from guardia.graph import analisar  # noqa: E402
from guardia.ml.data import CLASSES  # noqa: E402
from guardia.ml.predictor import Vitals  # noqa: E402
from guardia.safety.fonar import FONAR_INDICADORES, por_codigo  # noqa: E402

st.set_page_config(page_title="Guardiã AI — Atendimento", page_icon="🛡️", layout="wide")
st.title("🛡️ Guardiã AI — Atendimento pré-natal")
aviso()

# ---------------------------------------------------------------- entrada
exemplos = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((RAIZ / "examples").glob("*.json"))}


def _carregar_exemplo():
    # Campo com key guarda o próprio valor; ao trocar de exemplo, sobrescrevemos o estado.
    st.session_state["relato"] = exemplos.get(st.session_state["exemplo"], {}).get("relato", "")


escolha = st.selectbox("Carregar exemplo (dados sintéticos)", ["—"] + list(exemplos),
                       key="exemplo", on_change=_carregar_exemplo)
ex = exemplos.get(escolha, {"vitals": {}, "relato": ""})
v0 = {"idade": 28, "pa_sistolica": 110, "pa_diastolica": 70, "glicemia_mmol": 7.0,
      "temperatura_c": 36.7, "freq_cardiaca": 78, **ex["vitals"]}

st.subheader("1. Sinais vitais")
c = st.columns(6)
idade = c[0].number_input("Idade", 10, 60, int(v0["idade"]))
pas = c[1].number_input("PA sistólica (mmHg)", 60, 250, int(v0["pa_sistolica"]))
pad = c[2].number_input("PA diastólica (mmHg)", 30, 160, int(v0["pa_diastolica"]))
bs = c[3].number_input("Glicemia (mmol/L)", 2.0, 25.0, float(v0["glicemia_mmol"]), step=0.1)
temp = c[4].number_input("Temperatura (°C)", 34.0, 42.0, float(v0["temperatura_c"]), step=0.1)
fc = c[5].number_input("Frequência cardíaca (bpm)", 30, 200, int(v0["freq_cardiaca"]))

st.subheader("2. Relato (opcional)")
st.caption("Dados pessoais (nomes, CPF, telefone, endereço) são mascarados antes de qualquer envio à IA.")
st.session_state.setdefault("relato", "")
relato = st.text_area("Relato da paciente", height=130, key="relato")

if st.button("Analisar", type="primary", key="analisar"):
    try:
        vit = Vitals(idade=idade, pa_sistolica=pas, pa_diastolica=pad, glicemia_mmol=bs,
                     temperatura_c=temp, freq_cardiaca=fc)
    except ValidationError as e:
        for err in e.errors():
            st.error(err["msg"].replace("Value error, ", ""))
        st.stop()
    with st.spinner("Rodando o fluxo (modelo → relato → protocolos → parecer)…"):
        st.session_state["ultima"] = analisar(vit, relato, get_deps())
        st.session_state.pop("decisao_ok", None)

# ---------------------------------------------------------------- resultado
res = ultima()
if res:
    p = res["predicao"]
    st.divider()
    if res["prioridade"]:
        st.error("**Prioridade sugerida** — alto risco materno e/ou indicador grave no relato. "
                 "A decisão é da profissional.", icon="🚩")
    for e in res.get("erros", []):
        st.warning(f"Etapa com falha: {e}")

    col1, col2 = st.columns([1, 2])
    with col1:
        st.subheader("Risco materno (modelo)")
        st.markdown(f"### {CLASSE_PT[p.classe]}  \n`{p.classe}` · modelo {p.model_name} · limiar alto {p.limiar_alto:.2f}")
        st.bar_chart(pd.DataFrame({"probabilidade": p.probabilidades}), horizontal=True)
    with col2:
        st.subheader("Por que o modelo sugeriu isso (SHAP)")
        st.caption("Positivo = empurrou para a classe sugerida; negativo = puxou para longe.")
        df = pd.DataFrame([{"fator": f"{f.rotulo} = {f.valor:g}", "contribuição": f.contribuicao} for f in p.fatores])
        st.bar_chart(df.set_index("fator"), horizontal=True)

    st.subheader("Relato")
    a = res.get("analise")
    if a is None:
        st.markdown("_Sem relato informado ou análise indisponível._")
    else:
        st.markdown(f"**Resumo:** {a.resumo}")
        if not a.informacao_suficiente:
            st.info("A IA considerou o relato vago demais para avaliar risco de violência.")
        for i in a.indicadores:
            d = por_codigo(i.codigo)
            st.markdown(f"- {'🔴' if d.grave else '🟡'} **{i.codigo}** — {d.pergunta}  \n  > “{i.evidencia}” _(confiança {i.confianca})_")
        if not a.indicadores:
            st.markdown("Nenhum indicador de risco de violência encontrado.")

    st.subheader("Parecer de apoio")
    st.markdown(res["parecer"])
    with st.expander(f"Fontes consultadas ({len(res['trechos'])})"):
        for t in res["trechos"]:
            st.markdown(f"**{t.citacao()}** · similaridade {t.score:.2f}\n\n{t.texto}")
            st.divider()

    # ------------------------------------------------------------ decisão humana
    st.subheader("3. Decisão da profissional")
    st.caption("A IA sugere; quem decide é você. A decisão fica registrada na auditoria junto com a sugestão.")
    sugeridos = [i.codigo for i in a.indicadores] if a else []
    acao = st.radio("Ação", ["aceitar", "ajustar", "descartar"], horizontal=True, key="acao")
    classe_final = st.selectbox("Classe de risco final", CLASSES, index=CLASSES.index(p.classe),
                                format_func=lambda c: CLASSE_PT[c], key="classe_final")
    ind_final = st.multiselect("Indicadores confirmados", [d.codigo for d in FONAR_INDICADORES],
                               default=sugeridos, key="ind_final")
    just = st.text_area("Justificativa (obrigatória)", key="justificativa")
    prof = st.text_input("Profissional responsável", key="profissional")
    if st.button("Registrar decisão", key="salvar_decisao"):
        try:
            dec = Decisao(acao=acao, classe_final=classe_final, indicadores_finais=ind_final,
                          justificativa=just, profissional=prof)
            get_deps().audit.registrar_decisao(res["analise_id"], dec)
            st.session_state["decisao_ok"] = res["analise_id"]
        except ValidationError:
            st.error("Preencha a justificativa (mín. 10 caracteres) e o nome da profissional.")
    if st.session_state.get("decisao_ok") == res["analise_id"]:
        st.success(f"Decisão registrada na auditoria (análise {res['analise_id'][:8]}…).")
