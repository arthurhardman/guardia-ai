# 01 — Configuração: de onde vem cada valor

> Objetivo: entender como a aplicação decide qual LLM usar, qual limiar de risco aplicar e onde gravar a auditoria, **sem mexer em código**.

## A ideia

Todo valor configurável mora numa única classe: `Settings` em [`guardia/config.py:16`](../../guardia/config.py). Ela usa **pydantic-settings**, que lê os valores nesta ordem (quem vem antes ganha):

```mermaid
flowchart LR
  A[variável de ambiente<br/>GUARDIA_*] --> D[Settings]
  B[arquivo .env] --> D
  C[valor padrão no código] --> D
  D --> E[get_settings&#40;&#41;<br/>cacheado]
  E --> F[grafo, app, scripts]
```

- **Prefixo `GUARDIA_`** (`config.py:18`): `high_risk_threshold` vira a variável `GUARDIA_HIGH_RISK_THRESHOLD`.
- **Exceção:** a chave da Anthropic aceita o nome padrão `ANTHROPIC_API_KEY`, sem prefixo.
- **`SecretStr`:** a chave nunca aparece em `print`, logs ou auditoria. `public_dict()` (`config.py:45`) devolve a configuração **sem** a chave, só com `anthropic_api_key_definida: true/false`. É isso que a auditoria e a tela Bastidores mostram.
- **`get_settings()`** (`config.py:53`) é cacheado (`lru_cache`): o `.env` é lido uma vez por processo. **Mudou o `.env`? Reinicie** a API (uvicorn) ou o container.

## As variáveis que importam

| Variável | Padrão | O que muda |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | sem ela, o backend `claude` vira "LLM indisponível" (ML e RAG continuam) |
| `GUARDIA_LLM_BACKEND` | `claude` | `claude`, `ollama` (local) ou `mock` (regras, sem rede) |
| `GUARDIA_LLM_MODEL` | `claude-haiku-5-5` | qual modelo Claude |
| `GUARDIA_HIGH_RISK_THRESHOLD` | `0.35` | a partir de qual P(alto risco) o modelo sugere "alto risco" |
| `GUARDIA_RAG_TOP_K` | `4` | quantos trechos de protocolo vão para o parecer |
| `GUARDIA_AUDIT_PATH` | `audit/audit.jsonl` | onde a trilha de auditoria é gravada |
| `GUARDIA_PII_BACKEND` | `regex` | `regex` (só regras locais) ou `azure` (Azure Language + regras) |
| `GUARDIA_AZURE_LANGUAGE_ENDPOINT` / `_KEY` | — | recurso Language do Azure; sem eles, `azure` volta a `regex` |

A lista completa, comentada, está em [`.env.example`](../../.env.example).

> **Privacidade com `GUARDIA_PII_BACKEND=azure`.** O relato **bruto** vai ao Azure (Brasil Sul) para ser mascarado, e só depois segue para o Claude. Com `regex`, nada sai da máquina antes da anonimização. Se o Azure falhar, a análise usa as regras e o trace do nó `anonimizar` mostra `backend regras`, com o motivo em "Etapa com falha".

## Por que o limiar é 0,35 e não 0,5?

Errar um **alto risco** (falso negativo) é muito mais caro do que um alarme a mais. Com 0,35, o recall de alto risco no teste fica em **0,91**, contra **0,74** com 0,5. Detalhes em `notebooks/02_modelos.ipynb`.

## Tarefas do Arthur

1. **Crie o seu `.env`.** Rode `cp .env.example .env`, preencha `ANTHROPIC_API_KEY` e depois rode:
   `.venv/bin/python -c "from guardia.config import Settings; print(Settings().public_dict())"`
   **Esperado:** `'anthropic_api_key_definida': True`, e a chave **não** aparece no dicionário.
2. **Mude o limiar sem tocar no código.** O caso `examples/caso_limiar.json` tem P(alto) = 0,48:
   `GUARDIA_LLM_BACKEND=mock .venv/bin/python -m guardia.cli examples/caso_limiar.json`
   e depois a mesma coisa com `GUARDIA_HIGH_RISK_THRESHOLD=0.6` na frente.
   **Esperado:** com 0,35 sai `high risk` e "Prioridade sugerida: SIM". Com 0,6 sai `mid risk` e "Prioridade sugerida: não".
3. **Troque de backend.** Rode o mesmo caso com `GUARDIA_LLM_BACKEND=claude` (com a chave no `.env`) e compare o parecer com o do `mock`.
   **Esperado:** o `mock` começa com "[mock]"; o Claude escreve texto corrido, com citações `[documento, p. N]`.
