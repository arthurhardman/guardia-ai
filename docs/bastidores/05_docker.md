# 05 — Docker: a aplicação empacotada

> Objetivo: subir tudo com um comando e entender o que fica dentro da imagem e o que fica fora.

## O que vai onde

```mermaid
flowchart LR
  subgraph imagem[imagem guardia-ai]
    code[código guardia/ app/ scripts/]
    deps[dependências Python + torch CPU]
    emb[modelo de embeddings<br/>baixado no build]
  end
  subgraph host[seu Mac]
    kb[data/kb/ PDFs] -->|somente leitura| C
    mod[models/] -->|somente leitura| C
    aud[audit/] <-->|leitura e escrita| C
    env[.env] -->|variáveis| C
  end
  vol[(volume chroma)] <--> C[container]
  imagem --> C
```

- **Na imagem** ([`Dockerfile`](../../Dockerfile)): código, dependências e o modelo de embeddings. Depois que o modelo é baixado no build, a imagem liga `HF_HUB_OFFLINE=1`, então o container nunca depende de internet para os embeddings.
- **Fora da imagem** ([`docker-compose.yml`](../../docker-compose.yml)): PDFs e modelo (leitura), auditoria (escrita, visível no Mac) e o índice vetorial num **volume nomeado**.
- **Entrypoint** (`scripts/entrypoint.sh`): se o índice está vazio, indexa os PDFs; depois sobe o Streamlit na porta 8501.
- **Healthcheck:** o Docker consulta `/_stcore/health` a cada 15 s, e `docker ps` mostra `healthy`.
- **`.env` é opcional:** sem ele, a aplicação sobe e a parte de LLM aparece como indisponível.

> O disco do Docker Desktop deste Mac está no SSD (`/Volumes/KINGSTON/DockerDesktop`). Sem o SSD conectado, o Docker não sobe.

## Tarefas do Arthur

1. **Suba e veja a ingestão automática.** Rode `docker compose up -d --build` e depois `docker logs -f guardia-ai`.
   **Esperado** na primeira vez: `[entrypoint] índice vazio — rodando ingestão` e `3 arquivos → 1787 trechos`. Em `docker ps`, o container aparece como `healthy`; abra http://localhost:8501.
2. **Prove que o índice persiste.** Rode `docker compose down`, depois `docker compose up -d` e olhe os logs.
   **Esperado:** `[entrypoint] índice já existe — pulando ingestão`. Com `docker compose down -v`, o volume é apagado e a ingestão roda de novo.
3. **Veja a auditoria sair do container.** Faça uma análise na interface e rode `tail -1 audit/audit.jsonl` **no Mac**.
   **Esperado:** a linha nova aparece no Mac, porque `./audit` é montado dentro do container.
