# Guardiã AI — troca do Streamlit por FastAPI + React

Complementa `2026-12-12-guardia-ai-design.md`. Só a camada de interface muda; `guardia/` (grafo, ML, RAG, auditoria) fica como está.

## Por quê

Arthur quer uma interface com cara de aplicativo moderno e, principalmente, entender **como a aplicação roda por trás**. Separar front e API deixa isso visível: contrato HTTP documentado, CORS, dois containers, proxy reverso. React/Vite é a mesma família do front do Simplea, o que permite reaproveitar o que ele já sabe.

## Objetivos, não objetivos e anti-objetivos

- **Objetivos:** paridade com as 4 telas atuais (Atendimento, Pergunte aos protocolos, Auditoria e Bastidores), visual moderno e responsivo em português, API documentada em `/docs`, `docker compose up` subindo tudo e um guia `06_api_e_front.md`.
- **Não objetivos:** login e usuários (é uma demo local; isso entra no relatório como limitação), deploy em nuvem e streaming do parecer token a token.
- **Anti-objetivos:**
  - o front calcular ou decidir qualquer coisa; toda regra fica na API e no grafo;
  - qualquer dado pessoal sair do relato anonimizado: as respostas da API carregam só `relato_anon`;
  - perder o que o Streamlit já mostrava em Bastidores.

## Abordagens consideradas

1. **FastAPI + React (Vite, TypeScript).** Escolhida pelo Arthur: separação padrão de mercado e aproveita o que ele já conhece.
2. Next.js + FastAPI: traz renderização no servidor e um servidor Node extra, sem necessidade numa ferramenta interna.
3. Python puro moderno (Reflex ou NiceGUI): menos peças, mas esconde justamente a camada HTTP que o Arthur quer aprender.

## API (`guardia/api/`)

- Usa FastAPI e uvicorn. As dependências (`Deps.from_settings`) são criadas uma vez, no *lifespan* da aplicação.
- Rotas sob `/api`:
  - `POST /api/analises` recebe `{vitals, relato}` e devolve o estado da análise: predição, fatores, análise do relato, trechos, parecer, prioridade, trace, consulta ao RAG, `relato_anon`, prompts usados (analisador e redator), erros e `analise_id`.
  - `POST /api/analises/{id}/decisao` recebe a `Decisao` e devolve 201. Um id desconhecido dá 404; uma justificativa curta dá 422.
  - `GET /api/analises/{id}` devolve o registro da auditoria, com a decisão se houver.
  - `GET /api/auditoria` devolve a lista resumida mais a taxa de correção.
  - `POST /api/protocolos/perguntar` recebe `{pergunta, contexto}` e devolve `{resposta, trechos}`, já com o guardrail aplicado.
  - `GET /api/bastidores` devolve as arestas do grafo, o mermaid, o `public_dict()` e o `metadata.json` do modelo.
  - `GET /api/saude` devolve status, backend da LLM e total de trechos no índice.
  - `GET /api/exemplos` devolve os casos de `examples/`.
- **Erros de validação:** sinais vitais inválidos dão 422 com as mensagens em português que o `Vitals` já produz. A LLM indisponível **não** é erro HTTP: a resposta é 200 com `erros` preenchido, como no grafo.
- **CORS:** liberado só para a origem do Vite em desenvolvimento (`http://localhost:5173`), configurável por `GUARDIA_CORS_ORIGINS`. Em produção, front e API ficam na mesma origem via nginx.

## Front (`web/`)

- Vite, React e TypeScript, com Tailwind CSS e componentes shadcn/ui. TanStack Query faz as chamadas, react-router faz a navegação, Recharts desenha probabilidades e SHAP e `mermaid` (empacotado, sem CDN) desenha o grafo.
- As telas mantêm o conteúdo e o comportamento atuais:
  - **Atendimento:** formulário em °C com exemplos, resultado em cartões (prioridade, risco, SHAP, indicadores com evidência, parecer com fontes) e formulário de decisão.
  - **Protocolos:** pergunta com filtro de contexto, resposta e trechos.
  - **Auditoria:** métricas, tabela e detalhe JSON.
  - **Bastidores:** grafo, trace com ms da última análise, prompts, configuração e modelo.
- O aviso fixo aparece em toda tela.

## Docker

O compose passa a ter dois serviços:
- `api`: a imagem atual, rodando uvicorn na porta 8000, com o mesmo entrypoint de ingestão, os mesmos volumes e healthcheck em `/api/saude`;
- `web`: build *multi-stage* (Node faz o build e nginx serve os arquivos), na porta **8080**, repassando `/api/` para `api:8000`.

O Streamlit sai depois que o novo front passar nos testes.

## Testes

- **API:** pytest com o `TestClient` do FastAPI e backend `mock`. A jornada completa vai da análise à decisão e à auditoria, passando por 422 em português, 404 e ausência de PII nas respostas. Esses testes substituem `tests/test_app.py`.
- **Front:** Vitest e React Testing Library nas telas Atendimento e decisão, com a API simulada. Também há verificação manual no navegador.

## Fica a critério de quem constrói

Paleta e layout exatos, organização interna de componentes e o formato fino dos tipos TypeScript (que espelham as respostas da API).
