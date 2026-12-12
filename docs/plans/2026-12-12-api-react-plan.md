# Guardiã AI — API FastAPI + front React: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** substituir a interface Streamlit por uma API FastAPI e um front React, mantendo as 4 telas e todo o comportamento de segurança.

**Architecture:** `guardia/api/` expõe o grafo existente via HTTP. As dependências são criadas no lifespan, e as análises passam por um lock para que os prompts capturados sejam os da própria requisição. `web/` é um SPA Vite que chama `/api` e, no Docker, é servido por nginx, que também faz o proxy para a API.

**Tech Stack:**
- Back: FastAPI, uvicorn, httpx (TestClient).
- Front: Vite, React 19, TypeScript, Tailwind CSS 4, shadcn/ui, TanStack Query, react-router, Recharts, mermaid, Vitest, React Testing Library.

**Spec:** `docs/design/2026-12-12-api-react-design.md` (complementa `docs/design/2026-12-12-guardia-ai-design.md`)

## Global Constraints

- Nada em `guardia/` fora de `guardia/api/` muda de comportamento. Os 79 testes atuais continuam verdes, exceto `tests/test_app.py`, que sai na Tarefa 6.
- Respostas da API **nunca** contêm o campo `relato` (texto bruto): só `relato_anon`.
- Os testes de API usam `GUARDIA_LLM_BACKEND=mock`, auditoria e Chroma em `tmp_path`, sem rede.
- A interface é em português e recebe temperatura em °C. O `AVISO` fixo aparece em todas as telas.
- Nenhuma regra de negócio no front: classe, prioridade e indicadores vêm da API.
- Dependências novas do Python vão para o `pyproject.toml`. As do front vão para `web/package.json`, com o lockfile versionado.
- Portas: API 8000, Vite 5173 em desenvolvimento, nginx 8080 no Docker.

## Review Focus

1. **Duas análises simultâneas:** os prompts em Bastidores precisam ser os da própria análise (lock na API). Teste na Tarefa 1.
2. **Sinais vitais inválidos via API:** 422 com mensagens em português (por exemplo "menor que"), nunca 500. Teste na Tarefa 1.
3. **PII na resposta:** um CPF ou nome no relato não aparece em nenhum lugar do JSON de resposta, nem no de `/api/analises/{id}`. Teste na Tarefa 1.
4. **API fora do ar ou lenta no front:** a tela mostra erro amigável e um botão de tentar de novo, sem tela branca. Teste na Tarefa 4.
5. **Decisão duplicada ou para id inexistente:** 404 para id inexistente. Uma segunda decisão é aceita e a mais recente vale na auditoria; a taxa usa a última. Teste na Tarefa 2.

---

### Task 1: API — análise, decisão e saúde

**Files:**
- Create: `guardia/api/__init__.py`, `guardia/api/main.py`, `guardia/api/schemas.py`
- Modify: `pyproject.toml` (fastapi, uvicorn[standard]; httpx em dev), `guardia/config.py` (`cors_origins: list[str] = ["http://localhost:5173"]`)
- Test: `tests/api/__init__.py`, `tests/api/conftest.py`, `tests/api/test_analises.py`

**Interfaces:**
- Produces:
  - `create_app(settings: Settings | None = None) -> FastAPI`. O `lifespan` cria `Deps.from_settings` e guarda em `app.state.deps`; um `threading.Lock` em `app.state.lock`.
  - `POST /api/analises` com corpo `{vitals: Vitals, relato: str}`, resposta `AnaliseOut`.
  - `GET /api/analises/{id}` devolve `{analise: dict, decisao: dict | null}`, ou 404.
  - `POST /api/analises/{id}/decisao` com corpo `Decisao`, resposta 201 `{ok: true}`. Id desconhecido dá 404; `Decisao` inválida dá 422.
  - `GET /api/saude` devolve `{status: "ok", llm_backend, trechos_indice}`.
  - `GET /api/exemplos` devolve `[{nome, vitals, relato}]`.
  - `AnaliseOut`: `analise_id`, `predicao` (RiskPrediction), `analise` (AnaliseRelato | null), `trechos` (list[Trecho]), `parecer`, `prioridade`, `relato_anon`, `anon_contagem`, `consulta_rag`, `guardrail_removidos`, `erros`, `trace`, `prompts: {analisador: str, redator: str}`.
- Consumes: `Deps`, `analisar`, `Vitals`, `Decisao`, `AuditLog.listar/registrar_decisao`.

- [ ] **Step 1: testes (falhando)**, todos com `TestClient(create_app(Settings(_env_file=None, llm_backend="mock", audit_path=tmp/…, chroma_dir=tmp/…)))`:
  - `test_full_journey_analysis_then_decision`: POST do caso de alto risco dá 200, `predicao.classe == "high risk"`, `prioridade is True`, o parecer termina com AVISO e há 8 itens no trace. POST da decisão dá 201. GET `/api/analises/{id}` devolve `decisao.acao == "ajustar"`.
  - `test_invalid_vitals_422_portuguese`: diastólica 150 e sistólica 120 dão 422 e o corpo contém "menor que".
  - `test_response_never_contains_raw_relato_or_pii`: relato com "CPF 123.456.789-09, meu marido Ricardo" faz as strings `"123.456.789-09"`, `"Ricardo"` e a chave `"relato"` não aparecerem em `response.text` nem no GET por id.
  - `test_unknown_id_404` (GET e decisão); `test_short_justification_422`.
  - `test_concurrent_prompts_belong_to_own_request`: duas análises em threads com relatos distintos; cada `prompts.analisador` contém o seu próprio relato anonimizado.
  - `test_saude_and_exemplos`: `trechos_indice == 0` com índice vazio; `exemplos` contém `caso_alto_risco`.
- [ ] **Step 2:** rodar `pytest tests/api -q`. Esperado: falha porque `guardia.api` não existe.
- [ ] **Step 3:** implementar. Dentro do lock: rodar `analisar` e ler `deps.analyzer.ultimo_prompt` / `deps.writer.ultimo_prompt` (o que não estiver definido vira `""`). Converter `ValidationError` do `Vitals` em 422 com as mensagens, sem o prefixo "Value error, ". Aplicar CORS a partir de `settings.cors_origins`.
- [ ] **Step 4:** rodar `pytest -q`. Esperado: tudo verde.
- [ ] **Step 5:** commit `feat(api): FastAPI com análise, decisão e saúde`.

### Task 2: API — protocolos, auditoria e bastidores

**Files:**
- Modify: `guardia/api/main.py`, `guardia/api/schemas.py`
- Test: `tests/api/test_consultas.py`

**Interfaces:**
- Produces:
  - `POST /api/protocolos/perguntar` com `{pergunta: str (min 3), contexto: "todos"|"saude"|"seguranca"}` devolve `{resposta, trechos, erro: str|null}`. Índice vazio dá resposta 200 com `erro` "Base de protocolos não carregada…". LLM com falha dá `erro` preenchido e `trechos` mesmo assim.
  - `GET /api/auditoria` devolve `{total, com_decisao, taxa_correcao, itens: [{id, ts, classe_sugerida, indicadores_sugeridos, prioridade, decisao: {acao, classe_final, profissional} | null}]}`, mais recente primeiro. Com mais de uma decisão para o mesmo id, vale a última.
  - `GET /api/bastidores` devolve `{arestas: [{origem, destino, condicional: bool}], mermaid, config: public_dict, modelo: metadata | null}`.

- [ ] **Step 1: testes (falhando):**
  - `test_perguntar_with_ingested_kb`: ingestão com HashEmbeddings e make_pdf de `tests/rag/helpers.py`. A resposta tem trechos e passa pelo guardrail.
  - `test_perguntar_empty_index_reports_error`.
  - `test_auditoria_lists_latest_first_and_rate`: 2 análises e uma decisão "descartar" dão `taxa_correcao == 1.0` e `total == 2`.
  - `test_second_decision_wins`.
  - `test_bastidores_graph_and_config_without_secret`: há 9 arestas, uma condicional; `"anthropic_api_key"` não aparece no JSON.
- [ ] **Step 2:** rodar os testes e ver que falham.
- [ ] **Step 3:** implementar. A regra "a última decisão vale" fica no endpoint de auditoria. Se `AuditLog.taxa_correcao` não usar a última decisão, corrigir lá com o próprio teste.
- [ ] **Step 4:** rodar `pytest -q`. Esperado: tudo verde.
- [ ] **Step 5:** commit `feat(api): protocolos, auditoria e bastidores`.

### Task 3: Front — base do projeto, cliente da API e layout

**Files:**
- Create: `web/` (Vite react-ts), `web/src/api/client.ts`, `web/src/api/types.ts`, `web/src/components/Layout.tsx`, `web/src/components/Aviso.tsx`, `web/src/App.tsx` (rotas `/`, `/protocolos`, `/auditoria`, `/bastidores`), `web/vite.config.ts` (proxy `/api` → `http://localhost:8000`), `web/src/test/setup.ts`
- Test: `web/src/components/Layout.test.tsx`

**Interfaces:**
- Produces:
  - `api.analisar(body)`, `api.decidir(id, body)`, `api.analise(id)`, `api.perguntar(body)`, `api.auditoria()`, `api.bastidores()`, `api.saude()`, `api.exemplos()`. Todos usam `fetch('/api/...')`. Erro HTTP vira `ApiError {status, mensagens: string[]}` (422 usa `detail`).
  - `types.ts` espelha os schemas das Tarefas 1 e 2.
  - Estado da última análise compartilhado num `UltimaAnaliseContext`, usado pela tela Bastidores.

- [ ] **Step 1:** criar o projeto (`npm create vite@latest web -- --template react-ts`). Instalar e configurar Tailwind 4 e shadcn/ui (button, card, input, textarea, select, badge, table, tabs, alert, radio-group, label, skeleton, sonner), além de TanStack Query, react-router, recharts, mermaid, vitest, @testing-library/react, jsdom.
- [ ] **Step 2:** teste `Layout.test.tsx`: renderiza a navegação com as 4 entradas e o texto "Não é diagnóstico". Rodar e ver que falha.
- [ ] **Step 3:** implementar o layout (barra lateral no desktop, menu no mobile) e o aviso fixo.
- [ ] **Step 4:** `npm test -- --run` e `npm run build`. Esperado: verde e build sem erro de tipos.
- [ ] **Step 5:** commit `feat(web): base Vite/React com layout e cliente da API`.

### Task 4: Front — Atendimento e decisão

**Files:**
- Create: `web/src/pages/Atendimento.tsx`, `web/src/components/ResultadoAnalise.tsx`, `web/src/components/FormDecisao.tsx`, `web/src/components/ShapChart.tsx`
- Test: `web/src/pages/Atendimento.test.tsx`

- [ ] **Step 1: testes (falhando)**, com `api` simulado via `vi.mock`:
  - `fills example and shows result`: escolher `caso_alto_risco` preenche o relato; Analisar mostra "Alto risco", "Prioridade sugerida", o código `AMEACA_MORTE` com a evidência e o parecer.
  - `shows portuguese validation errors`: `ApiError` 422 com "pa_diastolica deve ser menor que pa_sistolica" mostra a mensagem.
  - `api down shows retry`: um erro de rede mostra "Não foi possível falar com a API" e o botão "Tentar de novo".
  - `decision requires justification and confirms`: registrar com justificativa curta é bloqueado no form (mín. 10 caracteres); com uma válida, chama `api.decidir` e mostra "Decisão registrada".
- [ ] **Step 2:** rodar e ver que falham.
- [ ] **Step 3:** implementar.
  - Formulário: 6 campos com os mesmos rótulos e faixas do Streamlit, select de exemplos e textarea do relato.
  - Resultado em cartões: prioridade, classe com probabilidades em barras, SHAP em barras divergentes, indicadores com 🔴/🟡 e evidência citada, parecer em markdown, fontes recolhíveis.
  - Decisão: ação, classe final, indicadores e justificativa.
- [ ] **Step 4:** `npm test -- --run` verde. Verificação manual no navegador com `uvicorn` + `npm run dev`.
- [ ] **Step 5:** commit `feat(web): tela de atendimento e decisão`.

### Task 5: Front — Protocolos, Auditoria e Bastidores

**Files:**
- Create: `web/src/pages/Protocolos.tsx`, `web/src/pages/Auditoria.tsx`, `web/src/pages/Bastidores.tsx`, `web/src/components/Mermaid.tsx`
- Test: `web/src/pages/Paginas.test.tsx`

- [ ] **Step 1: testes (falhando):**
  - `protocolos shows answer and sources`;
  - `auditoria shows rate and rows`;
  - `bastidores without analysis asks to run one`;
  - `bastidores with last analysis shows trace ms and prompts`.
- [ ] **Step 2:** rodar e ver que falham.
- [ ] **Step 3:** implementar. A tela Bastidores renderiza o mermaid de `/api/bastidores` (import dinâmico de `mermaid`), o trace como tabela com barra proporcional ao tempo, a consulta ao RAG, as fontes com score, os prompts em abas, a configuração e o modelo.
- [ ] **Step 4:** `npm test -- --run` e `npm run build` verdes. Conferir as 4 telas no navegador.
- [ ] **Step 5:** commit `feat(web): protocolos, auditoria e bastidores`.

### Task 6: Docker com dois serviços, saída do Streamlit e documentação

**Files:**
- Create: `web/Dockerfile` (node:22-alpine build → nginx:alpine), `web/nginx.conf` (SPA fallback; `location /api/ { proxy_pass http://api:8000; proxy_read_timeout 120s; }`), `docs/bastidores/06_api_e_front.md`
- Modify: `docker-compose.yml` (serviços `api` e `web`; `web` depende de `api` estar healthy; porta 8080), `Dockerfile` e `scripts/entrypoint.sh` (uvicorn `guardia.api.main:app` na 8000, healthcheck `/api/saude`), `README.md`, `docs/bastidores/02_*.md` e `05_docker.md` (onde citam Streamlit), `docs/relatorio.md` (interface), `docs/roteiro_video.md`, `pyproject.toml` (remover streamlit)
- Delete: `app/`, `tests/test_app.py`

- [ ] **Step 1:** `docker compose up -d --build`. Esperado: ambos healthy; `curl localhost:8080/api/saude` dá 200 com `trechos_indice` 1787; `curl localhost:8080/` serve o `index.html`; uma análise do caso de alto risco pela interface em http://localhost:8080 funciona.
- [ ] **Step 2:** guia 06: o caminho de um clique, do fetch ao proxy nginx, à rota FastAPI e ao grafo. Inclui o `/api/docs` e o CORS em desenvolvimento versus a mesma origem em produção. Tarefas do Arthur, executadas de verdade:
  - chamar `POST /api/analises` pelo `/api/docs`;
  - ver no DevTools a chamada e o tempo;
  - derrubar a API (`docker compose stop api`) e ver a tela de erro.
- [ ] **Step 3:** remover o Streamlit, atualizar os documentos e regenerar o PDF (`python scripts/build_relatorio.py`).
- [ ] **Step 4:** `pytest -q` e `cd web && npm test -- --run`. Esperado: tudo verde.
- [ ] **Step 5:** commit `feat: Docker com API + web; remove Streamlit; docs`.
