# 06 — A API e o front: quem conversa com quem

> Objetivo: entender o caminho do navegador até o grafo, e por que a regra de negócio fica toda no Python.

## As duas metades

```mermaid
flowchart LR
  N[navegador<br/>React] -->|GET/POST /api/...<br/>JSON| X{proxy}
  X -->|dev: Vite :5173| A
  X -->|Docker: nginx :8080| A[FastAPI :8000<br/>guardia/api/main.py]
  A --> G[grafo LangGraph<br/>guardia/graph.py]
  A --> AU[(audit/audit.jsonl)]
  A --> CH[(Chroma)]
```

- **O front não decide nada.** Ele mostra o que a API devolve: classe, prioridade, indicadores, parecer. Limiar, regra de prioridade, gravidade dos indicadores e validação de faixas ficam no Python. A tela recebe a gravidade pronta de `GET /api/fonar`. A única regra repetida no front é o mínimo de 10 caracteres da justificativa, para avisar antes de enviar; a API valida de novo.
- **Um endereço só.** O React sempre chama `/api/...` no mesmo endereço da página. No dev, o Vite repassa para a porta 8000 (`web/vite.config.ts`). No Docker, o nginx faz o mesmo (`web/nginx.conf`). Por isso não existe URL de API para configurar no front, e o CORS só importa quando você abre o front em outra origem.
- **Dependências carregadas uma vez.** `create_app` ([`guardia/api/main.py:43`](../../guardia/api/main.py)) usa um *lifespan*: na subida carrega modelo, índice, LLM e grafo em `app.state.deps`. Cada requisição só usa o que já está em memória.
- **Uma análise por vez.** `POST /api/analises` (`main.py:79`) roda o grafo dentro de um `threading.Lock`, para os prompts capturados na resposta (aba "Prompts" de Bastidores) serem da própria requisição, e não de outra que rodou ao mesmo tempo.
- **Erros em português.** O handler de validação (`main.py:57`) troca as mensagens do Pydantic por frases como `idade deve estar entre 10 e 60 (recebido 5)`. O front mostra essa lista como veio.
- **API fora do ar.** Com a API parada, o proxy responde 502. O cliente (`web/src/api/client.ts:30`) trata 502, 503 e 504 como "Não foi possível falar com a API." e a tela oferece "Tentar de novo".
- **Privacidade.** A resposta de uma análise traz `relato_anon` (com `[NOME]`), nunca o relato original.

## As rotas

| Rota | Tela | O que faz |
|---|---|---|
| `GET /api/saude` | rodapé (status) | backend do LLM, nº de trechos no índice e se há transcrição de áudio; também é o healthcheck do Docker |
| `GET /api/exemplos`, `GET /api/fonar` | Atendimento | casos de exemplo e catálogo de indicadores |
| `POST /api/analises` | Atendimento | roda o grafo e grava na auditoria |
| `POST /api/analises/{id}/decisao` | Atendimento | grava a decisão da profissional (201) |
| `POST /api/transcricoes` | Atendimento | áudio WAV 16 kHz (até 60 s) → texto, pelo Azure Speech; o áudio não é guardado |
| `POST /api/protocolos/perguntar` | Protocolos | RAG + resposta com citações |
| `GET /api/auditoria`, `GET /api/analises/{id}` | Auditoria | lista, taxa de correção e registro completo |
| `GET /api/bastidores` | Bastidores | grafo (mermaid), configuração sem a chave, metadata do modelo |

A documentação interativa (OpenAPI/Swagger) fica em http://localhost:8080/api/docs, onde dá para chamar cada rota pelo navegador.

## No front

| Peça | Para quê | Onde |
|---|---|---|
| TanStack Query | chamadas, cache e estados "carregando/erro" (`useQuery`, `useMutation`) | `web/src/pages/*.tsx` |
| `UltimaAnalise` (contexto React) | a tela Bastidores mostra o trace da última análise feita em Atendimento | `web/src/ultimaAnalise.tsx` |
| Recharts | barras do SHAP | `web/src/components/ShapChart.tsx` |
| mermaid | desenha o grafo; carregado só ao abrir Bastidores | `web/src/components/Mermaid.tsx` |
| Gravador | grava do microfone, reamostra para 16 kHz mono e monta o WAV no navegador | `web/src/audio/gravador.ts`, `wav.ts`, `components/GravadorRelato.tsx` |
| Vitest + Testing Library | testes das telas com a API simulada | `web/src/**/*.test.tsx` |

## Tarefas do Arthur

1. **Fale com a API sem o front.** Com `docker compose up -d`, rode `curl -s localhost:8080/api/saude`.
   **Esperado:** `{"status":"ok","llm_backend":"…","trechos_indice":1787}`.
2. **Provoque um erro de validação.** Envie uma idade fora da faixa:
   `curl -s -X POST localhost:8080/api/analises -H 'content-type: application/json' -d '{"vitals":{"idade":5,"pa_sistolica":120,"pa_diastolica":80,"glicemia_mmol":7,"temperatura_c":36.5,"freq_cardiaca":80}}'`
   **Esperado:** status 422 e `{"detail":["idade deve estar entre 10 e 60 (recebido 5)"]}`.
3. **Confira que o nome não volta.** Rode `curl -s -X POST localhost:8080/api/analises -H 'content-type: application/json' -d @examples/caso_alto_risco.json | grep -c Ricardo`.
   **Esperado:** `0`. O campo `relato_anon` traz `Meu companheiro [NOME] bebe…`.
4. **Derrube a API e veja a tela reagir.** Rode `docker stop guardia-api` e clique em **Analisar** em http://localhost:8080.
   **Esperado:** "Não foi possível falar com a API." e o botão **Tentar de novo**. Depois rode `docker start guardia-api`, espere `healthy` em `docker ps` e clique em **Tentar de novo**: o resultado aparece.
5. **Abra o Swagger.** Em http://localhost:8080/api/docs, abra `POST /api/protocolos/perguntar`, clique em *Try it out* e mande `{"pergunta":"quando encaminhar gestante hipertensa?","contexto":"saude"}`.
   **Esperado:** `trechos` do Manual de Gestação de Alto Risco com citações `[… p. N]`. Sem chave do Claude, `resposta` vem vazia e `erro` explica que o LLM está indisponível: a busca funciona sem LLM.
6. **Veja o front no modo dev.** Rode `.venv/bin/uvicorn guardia.api.main:app --reload --port 8000` num terminal e `cd web && npm run dev` em outro. Abra http://localhost:5173, mude um texto em `web/src/pages/Atendimento.tsx` e salve.
   **Esperado:** a página atualiza sozinha (*hot reload*), sem recarregar o navegador.
7. **Transcreva um áudio sem o navegador** (precisa do Azure Speech no `.env`). O macOS gera um WAV no formato certo com a voz em português:
   ```bash
   say -v Luciana -o /tmp/teste.wav --data-format=LEI16@16000 "Ele me empurrou ontem e disse que vai me matar"
   curl -s -X POST localhost:8080/api/transcricoes -H 'Content-Type: audio/wav' --data-binary @/tmp/teste.wav
   ```
   **Esperado:** `{"texto":"Ele me empurrou ontem e disse que vai me matar."}`. Sem a chave do Speech, a resposta é 404, "Transcrição não configurada", e o botão 🎤 não aparece na tela.
