"""API HTTP da Guardiã AI.

O grafo, o modelo e o índice são carregados UMA vez, quando a API sobe (lifespan),
e reaproveitados em todas as requisições.
"""
import json
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from guardia.api.schemas import (AnaliseIn, AnaliseOut, Exemplo, PerguntaIn, PerguntaOut, Prompts, Saude,
                                 TrechoOut)
from guardia.audio import AudioNaoEntendido
from guardia.audit import Decisao
from guardia.config import Settings, get_settings
from guardia.graph import Deps, analisar, build_graph
from guardia.safety.fonar import FONAR_INDICADORES
from guardia.safety.guardrails import sanitize_output

RAIZ = Path(__file__).resolve().parents[2]

# 60 s de WAV PCM 16 kHz mono = 1,92 MB; 2,5 MB dá folga para o cabeçalho e arredondamentos.
MAX_AUDIO = 2_500_000

_CAMPOS = {"justificativa": "Justificativa", "profissional": "Profissional", "pergunta": "Pergunta"}


def _mensagem(err: dict) -> str:
    """Mensagens de validação em português (as do Vitals já são; as genéricas traduzimos)."""
    campo = str(err["loc"][-1]) if err.get("loc") else "campo"
    nome = _CAMPOS.get(campo, campo)
    tipo = err.get("type", "")
    if tipo == "string_too_short":
        return f"{nome} precisa de pelo menos {err['ctx']['min_length']} caracteres"
    if tipo == "missing":
        return f"{nome} é obrigatório"
    if tipo in ("literal_error", "enum"):
        return f"{nome} com valor inválido"
    if tipo == "json_invalid":
        return "JSON inválido no corpo da requisição"
    if tipo in ("int_parsing", "int_from_float", "int_type"):
        return f"{nome} deve ser um número inteiro"
    if tipo in ("float_parsing", "float_type", "finite_number"):
        return f"{nome} deve ser um número"
    if tipo == "string_type":
        return f"{nome} deve ser um texto"
    if tipo == "list_type":
        return f"{nome} deve ser uma lista"
    if tipo == "value_error":
        return err["msg"].removeprefix("Value error, ")  # mensagens nossas, já em português
    return f"{nome} com valor inválido"


def create_app(settings: Settings | None = None, deps: Deps | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.deps = deps or Deps.from_settings(settings or get_settings())
        # Uma análise por vez: os prompts capturados (Bastidores) são os da própria requisição.
        app.state.lock = threading.Lock()
        yield

    app = FastAPI(title="Guardiã AI", version="0.2.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json",
                  description="Apoio à triagem de gestantes. Não é diagnóstico nem decisão.")
    origens = (deps.settings if deps else (settings or get_settings())).cors_origins
    app.add_middleware(CORSMiddleware, allow_origins=origens, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": [_mensagem(e) for e in exc.errors()]})

    def _deps(request: Request) -> Deps:
        return request.app.state.deps

    @app.get("/api/saude", response_model=Saude, tags=["sistema"])
    def saude(request: Request):
        d = _deps(request)
        return Saude(llm_backend=d.settings.llm_backend, trechos_indice=d.retriever.total(),
                     transcricao=d.speech is not None)

    @app.get("/api/exemplos", response_model=list[Exemplo], tags=["sistema"])
    def exemplos():
        return [Exemplo(nome=p.stem, **json.loads(p.read_text(encoding="utf-8")))
                for p in sorted((RAIZ / "examples").glob("*.json"))]

    @app.get("/api/fonar", tags=["sistema"])
    def fonar():
        """Catálogo de indicadores de risco do FONAR usado pela IA (e pela decisão humana)."""
        return [{"codigo": i.codigo, "pergunta": i.pergunta, "grave": i.grave} for i in FONAR_INDICADORES]

    @app.post("/api/analises", response_model=AnaliseOut, tags=["análise"])
    def criar_analise(body: AnaliseIn, request: Request):
        d = _deps(request)
        with request.app.state.lock:
            for peca in (d.analyzer, d.writer):
                if hasattr(peca, "ultimo_prompt"):
                    peca.ultimo_prompt = ""
            st = analisar(body.vitals, body.relato, d)
            prompts = Prompts(analisador=getattr(d.analyzer, "ultimo_prompt", "") or "",
                              redator=getattr(d.writer, "ultimo_prompt", "") or "")
        return AnaliseOut(
            analise_id=st["analise_id"], predicao=st["predicao"], anomalia=st.get("anomalia"),
            analise=st.get("analise"),
            trechos=[TrechoOut.de(t) for t in st.get("trechos", [])],
            parecer=st["parecer"], prioridade=st["prioridade"], relato_anon=st["relato_anon"],
            anon_contagem=st.get("anon_contagem", {}), consulta_rag=st.get("consulta_rag") or "",
            guardrail_removidos=st.get("guardrail_removidos", []), erros=st.get("erros", []),
            trace=st.get("trace", []), prompts=prompts)

    @app.post("/api/transcricoes", tags=["análise"],
              openapi_extra={"requestBody": {"content": {"audio/wav": {"schema": {"type": "string",
                                                                                   "format": "binary"}}}}})
    async def transcrever(request: Request):
        """Relato ditado: WAV PCM 16 kHz mono (até 60 s) → texto. O áudio não é guardado.
        Erros do Azure voltam como 424, nunca 502/503/504 (que o front lê como "API fora do ar")."""
        d = _deps(request)
        if d.speech is None:
            raise HTTPException(404, detail=["Transcrição não configurada (GUARDIA_AZURE_SPEECH_KEY)"])
        wav = await request.body()
        if not wav:
            raise HTTPException(422, detail=["Áudio vazio"])
        if len(wav) > MAX_AUDIO:
            raise HTTPException(413, detail=["Áudio grande demais: grave até 60 s"])
        try:
            # O cliente HTTP é síncrono: roda numa thread para não congelar as outras rotas.
            texto = await run_in_threadpool(d.speech.transcrever, wav)
        except AudioNaoEntendido:
            raise HTTPException(422, detail=["Não entendi o áudio. Fale mais perto do microfone e tente de novo."])
        except Exception as e:
            raise HTTPException(424, detail=[str(e)])
        return {"texto": texto}

    def _buscar(d: Deps, analise_id: str) -> tuple[dict, dict | None]:
        evs = d.audit.listar()
        analise = next((e for e in evs if e["tipo"] == "analise" and e["id"] == analise_id), None)
        if analise is None:
            raise HTTPException(404, detail=[f"Análise {analise_id} não encontrada"])
        decisoes = [e for e in evs if e["tipo"] == "decisao" and e["analise_id"] == analise_id]
        return analise, (decisoes[-1] if decisoes else None)

    @app.get("/api/analises/{analise_id}", tags=["análise"])
    def obter_analise(analise_id: str, request: Request):
        analise, decisao = _buscar(_deps(request), analise_id)
        return {"analise": analise, "decisao": decisao}

    @app.post("/api/analises/{analise_id}/decisao", status_code=201, tags=["análise"])
    def decidir(analise_id: str, body: Decisao, request: Request):
        d = _deps(request)
        _buscar(d, analise_id)
        d.audit.registrar_decisao(analise_id, body)
        return {"ok": True}

    @app.post("/api/protocolos/perguntar", response_model=PerguntaOut, tags=["protocolos"])
    def perguntar(body: PerguntaIn, request: Request):
        d = _deps(request)
        if d.retriever.vazio():
            return PerguntaOut(resposta="", trechos=[],
                               erro="Base de protocolos não carregada. Rode scripts/ingest.py.")
        trechos = d.retriever.buscar(body.pergunta, contexto=None if body.contexto == "todos" else body.contexto)
        saida = [TrechoOut.de(t) for t in trechos]
        try:
            with request.app.state.lock:
                resposta = sanitize_output(d.writer.responder(body.pergunta, trechos)).texto
        except Exception as e:  # LLM fora do ar: devolve os trechos mesmo assim
            return PerguntaOut(resposta="", trechos=saida, erro=f"LLM indisponível: {e}")
        return PerguntaOut(resposta=resposta, trechos=saida)

    @app.get("/api/auditoria", tags=["auditoria"])
    def auditoria(request: Request):
        d = _deps(request)
        evs = d.audit.listar()
        analises = [e for e in evs if e["tipo"] == "analise"]
        decisoes = {e["analise_id"]: e for e in evs if e["tipo"] == "decisao"}  # a última vence
        itens = [{"id": a["id"], "ts": a["ts"], "classe_sugerida": a["classe_sugerida"],
                  "indicadores_sugeridos": a["indicadores_sugeridos"], "prioridade": a.get("prioridade", False),
                  "decisao": ({k: decisoes[a["id"]][k] for k in ("acao", "classe_final", "profissional", "ts")}
                              if a["id"] in decisoes else None)}
                 for a in reversed(analises)]
        return {"total": len(analises), "com_decisao": len(decisoes),
                "taxa_correcao": d.audit.taxa_correcao(), "itens": itens}

    @app.get("/api/bastidores", tags=["sistema"])
    def bastidores(request: Request):
        d = _deps(request)
        g = build_graph(d).get_graph()
        meta = Path(d.settings.model_path).parent / "metadata.json"
        return {"arestas": [{"origem": e.source, "destino": e.target, "condicional": e.conditional} for e in g.edges],
                "mermaid": g.draw_mermaid(), "config": d.settings.public_dict(),
                "modelo": json.loads(meta.read_text()) if meta.exists() else None}

    return app


app = create_app()
