# 02 — O caminho de uma requisição

> Objetivo: seguir um clique em **Analisar** desde a tela até a linha gravada na auditoria.

O clique na tela React vira um `POST /api/analises`, e a FastAPI chama `graph.invoke` (o caminho até a API está no [guia 06](06_api_e_front.md)). Daqui em diante tudo acontece no Python.

## O grafo

O fluxo é um `StateGraph` do **LangGraph**, montado em `build_graph` ([`guardia/graph.py:92`](../../guardia/graph.py)). Cada nó é uma função pequena que lê o estado, devolve só o que mudou e grava uma linha de **trace**: nome do nó, resumo da entrada e da saída e tempo em ms.

```mermaid
flowchart TD
  S([Analisar]) --> A[anonimizar<br/>tira nome, CPF, telefone…]
  A --> P[prever_risco<br/>modelo de ML]
  P --> X[explicar<br/>SHAP]
  X -->|tem relato| R[analisar_relato<br/>LLM → indicadores FONAR]
  X -.->|relato vazio| B
  R --> B[buscar_protocolos<br/>RAG saúde + segurança]
  B --> G[gerar_parecer<br/>LLM com citações]
  G --> U[guardrail_saida<br/>remove dose, prescrição, diagnóstico]
  U --> L[registrar<br/>auditoria JSONL]
  L --> E([resposta JSON → tela])
```

## Nó a nó

| Nó | Onde | O que faz | Se der errado |
|---|---|---|---|
| `anonimizar` | `graph.py:93` → `safety/anonymize.py` | troca dados pessoais por `[NOME]`, `[CPF]`… **Daqui em diante só circula o texto anonimizado.** | — |
| `prever_risco` | `graph.py:99` → `ml/predictor.py:91` | probabilidades das 3 classes + regra do limiar | dados fora da faixa são barrados antes, com mensagem em português |
| `explicar` | `graph.py:104` | 6 fatores SHAP que mais pesaram | — |
| `analisar_relato` | `graph.py:108` → `llm/relato.py` | LLM devolve indicadores FONAR **com a frase literal** do relato como evidência | erro vai para `erros` e o fluxo segue |
| `buscar_protocolos` | `graph.py:116` | consulta de saúde (sempre) e de segurança (se houver indicador) | base vazia → aviso no parecer |
| `gerar_parecer` | `graph.py:136` → `llm/parecer.py` | parecer em 5 seções, citando `[doc, p. N]` | "LLM indisponível" + aviso |
| `guardrail_saida` | `graph.py:155` → `safety/guardrails.py` | remove frases com dose, prescrição ou diagnóstico e garante o AVISO no fim | — |
| `registrar` | `graph.py:160` → `audit.py:37` | grava tudo numa linha JSON, com `id` | — |

**Por que o relato vazio pula um nó?** É a aresta condicional `_tem_relato` (`graph.py:88`). Sem relato, não há o que a LLM analisar, e o parecer diz "Sem relato informado." em vez de inventar indicadores.

**Por que os erros não derrubam tudo?** Cada nó com LLM captura a exceção e a joga em `erros` (o estado *soma* listas com `operator.add`, `graph.py:55`). Quem decide é a profissional; ela recebe tudo o que funcionou e vê claramente o que falhou.

## A decisão humana

Depois do parecer, a profissional **aceita, ajusta ou descarta**, com justificativa obrigatória. `registrar_decisao` (`audit.py:42`) grava um segundo evento ligado ao `id` da análise. O parecer da IA **nunca é editado**: sugestão e decisão ficam lado a lado. A página Auditoria calcula a **taxa de correção humana** (`audit.py:53`).

## Tarefas do Arthur

1. **Ache sua análise na auditoria.** Rode:
   `GUARDIA_LLM_BACKEND=mock .venv/bin/python -m guardia.cli examples/caso_alto_risco.json`
   copie o `Análise: <id>` e rode `grep <8 primeiros caracteres do id> audit/audit.jsonl | python -m json.tool | less`.
   **Esperado:** em `relato_anon` aparece `[NOME]`, e o nome "Ricardo" **não** aparece em nenhum lugar do arquivo.
2. **Veja o nó pulado.** Rode o CLI com `examples/caso_baixo_sem_relato.json`.
   **Esperado:** o trace tem 7 nós, sem `analisar_relato`, e o parecer começa com "Sem relato informado."
3. **Compare mock × Claude na tela Bastidores.** Rode a mesma análise na interface com os dois backends.
   **Esperado:** os tempos de `analisar_relato` e `gerar_parecer` saltam de ~0 ms (mock) para segundos (Claude). Os outros nós mal mudam.
