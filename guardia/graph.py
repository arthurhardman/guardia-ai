"""Fluxo principal da Guardiã AI, orquestrado com LangGraph.

    anonimizar → prever_risco → checar_anomalia → explicar ─┬─(com relato)→ analisar_relato ─┐
                                                            └─(sem relato)───────────────────┤
                                                                           ▼
                     registrar ← guardrail_saida ← gerar_parecer ← buscar_protocolos

Cada nó devolve só as chaves do estado que ele altera, mais um item de `trace`
(nome, resumo da entrada, resumo da saída, tempo em ms) — é isso que a aba
Bastidores mostra.
"""
import hashlib
import operator
import time
from dataclasses import dataclass
from typing import Annotated, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from guardia.audio import AzureSpeech, build_speech
from guardia.audit import AuditLog
from guardia.config import Settings
from guardia.llm.factory import build_components
from guardia.llm.parecer import ParecerContexto, ParecerWriter
from guardia.llm.relato import RelatoAnalyzer
from guardia.llm.schemas import AnaliseRelato, Trecho
from guardia.ml.anomaly import AnomaliaResult, AnomalyDetector, carregar_detector
from guardia.ml.predictor import RiskPrediction, RiskPredictor, Vitals
from guardia.rag.store import Retriever
from guardia.safety.pii_azure import AzurePII, anonimizar_relato, build_pii
from guardia.safety.fonar import por_codigo
from guardia.safety.guardrails import AVISO, sanitize_output

NOS = ["anonimizar", "prever_risco", "checar_anomalia", "explicar", "analisar_relato",
       "buscar_protocolos", "gerar_parecer", "guardrail_saida", "registrar"]


class TraceItem(TypedDict):
    no: str
    entrada_resumo: str
    saida_resumo: str
    ms: float


class GuardiaState(TypedDict, total=False):
    vitals: Vitals
    relato: str
    relato_anon: str
    anon_contagem: dict
    predicao: RiskPrediction
    anomalia: AnomaliaResult | None
    analise: AnaliseRelato | None
    trechos: list[Trecho]
    consulta_rag: str
    prioridade: bool
    parecer: str
    guardrail_removidos: list[str]
    erros: Annotated[list[str], operator.add]
    trace: Annotated[list[TraceItem], operator.add]
    analise_id: str


@dataclass
class Deps:
    predictor: RiskPredictor
    analyzer: RelatoAnalyzer
    retriever: Retriever
    writer: ParecerWriter
    audit: AuditLog
    settings: Settings
    anomalia: AnomalyDetector | None = None  # sem o artefato, a análise segue sem esse sinal
    pii: AzurePII | None = None  # None = só regras locais (GUARDIA_PII_BACKEND=regex)
    speech: AzureSpeech | None = None  # None = sem transcrição de áudio

    @classmethod
    def from_settings(cls, s: Settings) -> "Deps":
        analyzer, writer = build_components(s)
        anomalia = carregar_detector(s.anomaly_path)
        return cls(predictor=RiskPredictor.load(s.model_path, s.high_risk_threshold),
                   analyzer=analyzer, retriever=Retriever(s), writer=writer,
                   audit=AuditLog(s.audit_path), settings=s, anomalia=anomalia, pii=build_pii(s),
                   speech=build_speech(s))


def _no(nome: str, fn: Callable[[GuardiaState], tuple[dict, str, str]]):
    """Envolve um nó: mede o tempo e acrescenta o item de trace."""
    def run(state: GuardiaState) -> dict:
        t0 = time.perf_counter()
        update, entrada, saida = fn(state)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return {**update, "trace": [TraceItem(no=nome, entrada_resumo=entrada, saida_resumo=saida, ms=ms)]}
    run.__name__ = nome
    return run


def _tem_relato(state: GuardiaState) -> bool:
    return bool(state.get("relato_anon", "").strip())


def build_graph(deps: Deps):
    def anonimizar(st):
        r, erro = anonimizar_relato(st.get("relato", "") or "", deps.pii)
        backend = "azure+regras" if deps.pii and not erro else "regras"
        update = {"relato_anon": r.texto, "anon_contagem": r.contagem}
        if erro:
            update["erros"] = [f"anonimizar: {erro}"]
        return (update, f"{len(st.get('relato', '') or '')} caracteres",
                f"backend {backend} — substituições: {r.contagem or 'nenhuma'}")

    def prever_risco(st):
        p = deps.predictor.predict(st["vitals"])
        return ({"predicao": p}, str(st["vitals"].to_features()),
                f"{p.classe} — P(high)={p.probabilidades['high risk']:.2f} (limiar {p.limiar_alto})")

    def checar_anomalia(st):
        entrada = str(st["vitals"].to_features())
        if deps.anomalia is None:
            return {"anomalia": None}, entrada, "modelo de anomalia não treinado (rode scripts/train.py)"
        try:
            r = deps.anomalia.avaliar(st["vitals"])
        except Exception as e:  # o sinal é um extra: a análise segue sem ele
            return {"anomalia": None, "erros": [f"checar_anomalia: {e}"]}, entrada, f"ERRO: {e}"
        if not r.alerta:
            return {"anomalia": r}, entrada, f"dentro do padrão (score {r.score:+.3f})"
        partes = [f"combinação atípica (score {r.score:+.3f})"] if r.anomalo else []
        if r.fora_da_faixa:
            partes.append("fora da faixa: " + ", ".join(f.rotulo for f in r.fora_da_faixa))
        return {"anomalia": r}, entrada, "; ".join(partes)

    def explicar(st):
        top = ", ".join(f"{f.rotulo} {f.contribuicao:+.3f}" for f in st["predicao"].fatores[:3])
        return {}, f"modelo {st['predicao'].model_name}", f"top fatores: {top}"

    def analisar_relato(st):
        try:
            a = deps.analyzer.analisar(st["relato_anon"])
            return ({"analise": a}, f"{len(st['relato_anon'].split())} palavras (anonimizado)",
                    f"{len(a.indicadores)} indicadores: {[i.codigo for i in a.indicadores]}")
        except Exception as e:  # LLM fora do ar: segue sem análise do relato
            return ({"analise": None, "erros": [f"analisar_relato: {e}"]}, "relato anonimizado", f"ERRO: {e}")

    def buscar_protocolos(st):
        p, a = st["predicao"], st.get("analise")
        graves = [i for i in (a.indicadores if a else []) if por_codigo(i.codigo).grave]
        prioridade = p.classe == "high risk" or bool(graves)
        k = deps.settings.rag_top_k
        nivel = {"high risk": "alto", "mid risk": "médio", "low risk": "baixo"}[p.classe]
        consulta_saude = f"gestação de risco {nivel}: " + ", ".join(f.rotulo for f in p.fatores[:3])
        if p.classe == "high risk":
            consulta_saude += "; encaminhamento ao pré-natal de alto risco"
        consultas = [("saude", consulta_saude)]
        if a and a.indicadores:
            consultas.append(("seguranca", "violência doméstica contra a mulher: " +
                              "; ".join(por_codigo(i.codigo).pergunta for i in a.indicadores[:3])))
        # Com relato, divide o top-k entre saúde e segurança para não deixar um lado sem fonte.
        k_cada = max(1, k // len(consultas))
        trechos = [t for ctx, q in consultas for t in deps.retriever.buscar(q, k=k_cada, contexto=ctx)]
        consulta = " | ".join(q for _, q in consultas)
        return ({"trechos": trechos, "consulta_rag": consulta, "prioridade": prioridade},
                consulta[:120], f"{len(trechos)} trechos: " + ", ".join(t.citacao() for t in trechos))

    def gerar_parecer(st):
        prefixos = []
        if not _tem_relato(st):
            prefixos.append("Sem relato informado.")
        if not st.get("trechos"):
            prefixos.append("Base de protocolos não carregada." if deps.retriever.vazio()
                            else "Nenhum trecho de protocolo relevante encontrado.")
        ctx = ParecerContexto(predicao=st["predicao"], analise=st.get("analise"),
                              trechos=st.get("trechos", []), prioridade=st["prioridade"],
                              anomalia=st.get("anomalia"))
        erros = []
        try:
            corpo = deps.writer.escrever(ctx)
        except Exception as e:
            corpo = "LLM indisponível: análise sem parecer textual. " + AVISO
            erros.append(f"gerar_parecer: {e}")
        texto = "\n\n".join(prefixos + [corpo])
        return ({"parecer": texto, "erros": erros}, f"prioridade={st['prioridade']}",
                f"{len(texto.split())} palavras" + (f" — ERRO: {erros[0]}" if erros else ""))

    def guardrail_saida(st):
        r = sanitize_output(st["parecer"])
        return ({"parecer": r.texto, "guardrail_removidos": r.removidos},
                f"{len(st['parecer'])} caracteres", f"{len(r.removidos)} frases removidas")

    def registrar(st):
        p, a = st["predicao"], st.get("analise")
        reg = {
            "entrada_hash": hashlib.sha256(st["relato_anon"].encode()).hexdigest(),
            "relato_anon": st["relato_anon"],
            "anon_contagem": st.get("anon_contagem", {}),
            "vitals": st["vitals"].model_dump(),
            "modelo": p.model_name,
            "predicao": p.model_dump(),
            "classe_sugerida": p.classe,
            "anomalia": st["anomalia"].model_dump() if st.get("anomalia") else None,
            "analise_relato": a.model_dump() if a else None,
            "indicadores_sugeridos": [i.codigo for i in a.indicadores] if a else [],
            "consulta_rag": st.get("consulta_rag"),
            "fontes": [{"doc": t.doc, "pagina": t.pagina, "score": round(t.score, 3)} for t in st.get("trechos", [])],
            "prioridade": st["prioridade"],
            "parecer": st["parecer"],
            "guardrail_removidos": st.get("guardrail_removidos", []),
            "erros": st.get("erros", []),
            "trace": st.get("trace", []),
            "config": deps.settings.public_dict(),
        }
        aid = deps.audit.registrar_analise(reg)
        return {"analise_id": aid}, "estado completo", f"análise {aid[:8]}… gravada em {deps.audit.path}"

    g = StateGraph(GuardiaState)
    for nome, fn in [("anonimizar", anonimizar), ("prever_risco", prever_risco),
                     ("checar_anomalia", checar_anomalia), ("explicar", explicar),
                     ("analisar_relato", analisar_relato), ("buscar_protocolos", buscar_protocolos),
                     ("gerar_parecer", gerar_parecer), ("guardrail_saida", guardrail_saida),
                     ("registrar", registrar)]:
        g.add_node(nome, _no(nome, fn))
    g.add_edge(START, "anonimizar")
    g.add_edge("anonimizar", "prever_risco")
    g.add_edge("prever_risco", "checar_anomalia")
    g.add_edge("checar_anomalia", "explicar")
    g.add_conditional_edges("explicar", lambda st: "analisar_relato" if _tem_relato(st) else "buscar_protocolos",
                            {"analisar_relato": "analisar_relato", "buscar_protocolos": "buscar_protocolos"})
    g.add_edge("analisar_relato", "buscar_protocolos")
    g.add_edge("buscar_protocolos", "gerar_parecer")
    g.add_edge("gerar_parecer", "guardrail_saida")
    g.add_edge("guardrail_saida", "registrar")
    g.add_edge("registrar", END)
    return g.compile()


def analisar(vitals: Vitals, relato: str, deps: Deps) -> GuardiaState:
    return build_graph(deps).invoke({"vitals": vitals, "relato": relato, "erros": [], "trace": []})
