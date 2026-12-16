# 🛡️ Guardiã AI

**Apoio à triagem de gestantes no pré-natal**, combinando risco clínico e risco de violência doméstica.
Projeto do Hackathon da Fase 5 da pós **IA para Devs (FIAP POSTECH)**.

> ⚠️ **Análise de apoio gerada por IA. Não é diagnóstico nem decisão: a conduta é da profissional responsável.**
> A aplicação não prescreve, não diagnostica e não toma decisões automáticas de segurança. Todos os dados usados são públicos ou sintéticos.

## O problema

Na consulta de pré-natal, a mesma profissional precisa perceber dois riscos que costumam ser vistos separados:

- **Risco materno:** hipertensão, glicemia e outros sinais de gestação de alto risco.
- **Risco de violência:** a gestação é um período de aumento da violência por parceiro íntimo, e os sinais aparecem no relato da paciente.

A Guardiã AI organiza esses dois sinais num único parecer de apoio, com as fontes citadas. Quem decide é a profissional, e a decisão dela fica registrada.

## Como funciona

```mermaid
flowchart TD
  S([sinais vitais + relato<br/>digitado ou ditado 🎤]) --> A[anonimizar<br/>LGPD: regras ou Azure Language + regras]
  A --> P[prever_risco<br/>Random Forest]
  P --> N[checar_anomalia<br/>fora do padrão do treino?<br/>Isolation Forest + faixas]
  N --> X[explicar<br/>SHAP]
  X -->|tem relato| R[analisar_relato<br/>Claude → indicadores FONAR]
  X -.->|sem relato| B
  R --> B[buscar_protocolos<br/>RAG: Ministério da Saúde + FONAR]
  B --> G[gerar_parecer<br/>Claude, com citações]
  G --> U[guardrail_saida<br/>sem dose, prescrição ou diagnóstico]
  U --> L[registrar<br/>auditoria JSONL]
  L --> H([decisão humana: aceitar, ajustar ou descartar])
```

| Peça | Tecnologia | Onde |
|---|---|---|
| Orquestração | LangGraph `StateGraph`, com trace por nó | `guardia/graph.py` |
| Risco materno | scikit-learn / XGBoost + SHAP | `guardia/ml/` |
| Relato e parecer | Claude (`claude-haiku-5-5`) via LangChain, saída estruturada | `guardia/llm/` |
| Protocolos | ChromaDB + embeddings multilíngues locais | `guardia/rag/` |
| Segurança | anonimização (regras ou Azure Language), guardrail de saída, catálogo FONAR | `guardia/safety/` |
| Fora do padrão | Isolation Forest + faixas do treino | `guardia/ml/anomaly.py` |
| Relato por áudio | Azure Speech (REST, até 55 s por gravação; o áudio não é guardado) | `guardia/audio.py`, `web/src/audio/` |
| Auditoria | JSONL só de acréscimo + taxa de correção humana | `guardia/audit.py` |
| API | FastAPI (`/api/...`, documentação em `/api/docs`) | `guardia/api/` |
| Interface | React + Vite + Tailwind: Atendimento, Protocolos, Auditoria, Bastidores | `web/` |

## Como rodar

### Com Docker (recomendado)

**Nenhuma chave é obrigatória.** Os modelos treinados já estão no repositório. Só os PDFs dos protocolos precisam ser baixados à mão.

1. Instale e abra o Docker Desktop.
2. Clone e crie o `.env`:
   ```bash
   git clone https://github.com/arthurhardman/guardia-ai.git && cd guardia-ai
   cp .env.example .env
   ```
3. No `.env`, escolha o LLM:
   - **Sem chave:** `GUARDIA_LLM_BACKEND=mock`. Relato e parecer usam respostas fixas, sem rede.
   - **Com chave da Anthropic:** deixe `GUARDIA_LLM_BACKEND=claude` e preencha `ANTHROPIC_API_KEY`.
   - Com `claude` e sem chave, a aplicação sobe, mas as etapas do LLM aparecem como "Etapa com falha".
4. Baixe os 3 PDFs **pelo navegador** e salve em `data/kb/` com exatamente estes nomes. Eles não vão para o Git, e o gov.br bloqueia download automático.

   | salvar como | baixar de |
   |---|---|
   | `manual_gestacao_alto_risco_2022.pdf` | https://bvsms.saude.gov.br/bvs/publicacoes/manual_gestacao_alto_risco.pdf |
   | `resolucao_cnj_cnmp_5_2020_fonar.pdf` | https://atos.cnj.jus.br/files/compilado190716202508066893a7e440efa.pdf |
   | `norma_tecnica_violencia_sexual.pdf` | https://bibliotecadigital.mj.gov.br/bitstream/1/2313/1/atencao_humanizada_pessoas_situacao_violencia_sexual.pdf |

5. Suba:
   ```bash
   docker compose up -d --build
   ```
   A primeira subida demora alguns minutos: baixa o modelo de embeddings e indexa os PDFs. Depois abra http://localhost:8080.

São dois containers: `api` (FastAPI, porta interna 8000) e `web` (nginx com o React, que repassa `/api` para a `api`).

**Se algo não funcionar**

| Sintoma | O que fazer |
|---|---|
| Aba Protocolos vazia, parecer sem citações | Faltam os PDFs em `data/kb/`. Coloque-os e rode `docker compose restart api`: ele indexa na subida. |
| "Etapa com falha" no relato e no parecer | Sem chave do Claude. Use `GUARDIA_LLM_BACKEND=mock` ou preencha `ANTHROPIC_API_KEY`, e rode `docker compose up -d`. |
| Erro de porta 8080 em uso | Troque `"8080:80"` no `docker-compose.yml` (ex.: `"8081:80"`) e abra essa porta. |
| Sem botão de gravar áudio | Esperado sem `GUARDIA_AZURE_SPEECH_KEY`. Digite o relato. |
| `web` não sobe | Ele espera a `api` ficar saudável. Veja `docker compose logs api`. |

Os recursos do Azure (áudio e anonimização pelo Azure Language) são opcionais. Sem eles, a anonimização usa as regras locais.

### Local (venv)

```bash
python3.12 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python scripts/download_data.py   # dataset UCI
.venv/bin/python scripts/train.py           # treina e grava models/
.venv/bin/python scripts/ingest.py          # indexa data/kb/*.pdf (ver data/kb/FONTES.md)
.venv/bin/uvicorn guardia.api.main:app --reload --port 8000   # terminal 1: API
cd web && npm install && npm run dev                          # terminal 2: front em http://localhost:5173
```

No modo dev, o Vite repassa `/api` para a porta 8000. A documentação interativa da API fica em http://localhost:8000/api/docs.

- Linha de comando: `.venv/bin/python -m guardia.cli examples/caso_alto_risco.json`
- Testes, sem rede e sem LLM real: `.venv/bin/pytest -q` (API e núcleo) e `cd web && npm test -- --run` (telas)

### Variáveis de ambiente

| Variável | Padrão | Para quê |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | chave do Claude |
| `GUARDIA_LLM_BACKEND` | `claude` | `claude`, `ollama` ou `mock` |
| `GUARDIA_LLM_MODEL` | `claude-haiku-5-5` | modelo Claude |
| `GUARDIA_HIGH_RISK_THRESHOLD` | `0.35` | limiar de P(alto risco) |
| `GUARDIA_RAG_TOP_K` | `4` | trechos de protocolo por consulta |
| `GUARDIA_AUDIT_PATH` | `audit/audit.jsonl` | trilha de auditoria |

A lista completa, comentada, está em `.env.example`.

## Resultados

**Risco materno.** Dataset UCI *Maternal Health Risk*: 1.014 linhas, mas **562 duplicadas**, o que deixa 451 válidas.

| Modelo (validação cruzada, 5 dobras) | Recall alto risco | F1 macro |
|---|---|---|
| Regressão Logística | 0,65 | 0,54 |
| **Random Forest** (escolhido) | **0,76** | **0,61** |
| XGBoost | 0,72 | 0,61 |

No teste (91 casos), o Random Forest teve recall de alto risco 0,87 e F1 macro 0,62. A aplicação usa um **limiar de 0,35** sobre P(alto risco), que eleva o recall de alto risco no teste para **0,91** (precisão 0,72): errar um alto risco custa mais do que um alarme a mais.

**Indicadores de violência.** 30 relatos sintéticos rotulados. A linha de base por palavras-chave (backend `mock`) teve F1 0,86 e **recall dos indicadores graves 0,93**. O Claude (`claude-haiku-5-5`) teve F1 0,91 e **recall dos graves 1,00**: errou por excesso, nunca deixou passar um indicador esperado. Para repetir: `GUARDIA_LLM_BACKEND=claude python scripts/eval_fonar.py`.

**RAG.** 15 perguntas, k=5. Com filtro de contexto: hit@1 0,87 e **hit@5 1,00**.

Os detalhes estão em `notebooks/01` a `04`, `results/` e no [relatório técnico](docs/relatorio.md).

## Limitações

- O dataset é pequeno (451 casos), de uma única região (Bangladesh) e não tem idade gestacional nem histórico. O modelo serve para demonstrar o fluxo, não para uso clínico.
- Os relatos de avaliação são sintéticos e escritos pela mesma equipe que escreveu o baseline, então as métricas do `mock` são otimistas.
- A anonimização usa regras e uma lista de nomes comuns: reduz risco, mas não garante anonimização completa.
- O RAG cobre 3 documentos públicos. Uma pergunta fora deles recebe "informação insuficiente nos protocolos consultados".

## Aprender por dentro

Os guias em [`docs/bastidores/`](docs/bastidores/) explicam cada camada e terminam com exercícios práticos:
[configuração](docs/bastidores/01_configuracao.md) ·
[caminho da requisição](docs/bastidores/02_caminho_da_requisicao.md) ·
[ML em produção](docs/bastidores/03_ml_em_producao.md) ·
[RAG por dentro](docs/bastidores/04_rag_por_dentro.md) ·
[Docker](docs/bastidores/05_docker.md) ·
[API e front](docs/bastidores/06_api_e_front.md).

## Fontes

Os protocolos estão listados em `data/kb/FONTES.md`: Manual de Gestação de Alto Risco (MS, 2022), Resolução Conjunta CNJ/CNMP 5/2020 (FONAR) e a Norma Técnica de Atenção Humanizada às Pessoas em Situação de Violência Sexual.
