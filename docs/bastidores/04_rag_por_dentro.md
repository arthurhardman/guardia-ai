# 04 — RAG por dentro

> Objetivo: entender como 3 PDFs viram 1.787 trechos pesquisáveis e como o parecer cita a página certa.

## Ingestão (uma vez)

```mermaid
flowchart LR
  P[data/kb/*.pdf] --> R[pypdf<br/>página por página]
  F[data/kb/FONTES.md<br/>título e contexto] --> R
  R --> S[RecursiveCharacterTextSplitter<br/>1000 caracteres, 150 de sobreposição]
  S --> E[embeddings<br/>MiniLM multilíngue]
  E --> C[(ChromaDB<br/>chroma/)]
```

`ingest` ([`rag/store.py`](../../guardia/rag/store.py)) lê cada PDF **página por página** e guarda nos metadados de cada trecho: `doc` (título), `arquivo`, `pagina` e `contexto` (`saude` ou `seguranca`, vindo do `FONTES.md`). É daí que sai a citação `[Manual de Gestação de Alto Risco (MS, 2022), p. 22]`.

- **Embeddings:** `paraphrase-multilingual-MiniLM-L12-v2`, que roda local, entende português e não custa nada por chamada.
- **Similaridade de cosseno**, com vetores normalizados.
- **Sem internet depois do primeiro download:** se o modelo já está no cache, ele é carregado em modo offline (`_preparar_hf`). Antes dessa correção, uma rede lenta travava a análise.

## Busca (a cada análise)

`Retriever.buscar` monta um **filtro de contexto**. Na análise, o grafo faz **duas** buscas: saúde (sempre) e segurança (só se a LLM achou indicador de violência). Sem esse filtro, o manual de gestação, que é enorme, "roubava" as perguntas de violência.

| Avaliação (15 perguntas, k=5) | hit@1 | hit@3 | hit@5 |
|---|---|---|---|
| sem filtro | 0,80 | 0,93 | 0,93 |
| com filtro de contexto | **0,87** | 0,93 | **1,00** |

`scripts/eval_rag.py` → `results/eval_rag.json`.

## Tarefas do Arthur

1. **Mude o `top_k`.** Rode `GUARDIA_RAG_TOP_K=2` e depois `GUARDIA_RAG_TOP_K=8` com `examples/caso_alto_risco.json` (backend mock).
   **Esperado:** o nó `buscar_protocolos` mostra "2 trechos" e depois "8 trechos", e o tempo do nó cresce (~230 ms → ~600 ms).
2. **Veja o filtro em ação.** Pergunte "ameaça de morte pelo companheiro" na página *Pergunte aos protocolos*, primeiro com "todos" e depois com "seguranca".
   **Esperado:** em "todos" aparece um trecho do Manual de Gestação no meio; em "seguranca" só aparecem FONAR e a Norma Técnica.
3. **Reindexe.** Apague `chroma/` e rode `.venv/bin/python scripts/ingest.py`.
   **Esperado:** `3 arquivos → 1787 trechos`, em 1 a 2 minutos.
