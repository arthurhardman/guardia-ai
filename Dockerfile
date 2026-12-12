# Guardiã AI — imagem da API (FastAPI + grafo + modelo + RAG). O front fica em web/Dockerfile.
FROM python:3.12-slim

# libgomp1: paralelismo do XGBoost/scikit-learn
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf \
    GUARDIA_CHROMA_DIR=/app/chroma

# 1) dependências (camada cacheada enquanto o pyproject não muda)
COPY pyproject.toml README.md ./
RUN mkdir guardia && touch guardia/__init__.py \
    && pip install --extra-index-url https://download.pytorch.org/whl/cpu -e . \
    && rm -rf guardia

# 2) modelo de embeddings baixado no build (não em tempo de execução)
ARG EMBEDDING_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('${EMBEDDING_MODEL}')"
# daqui em diante o modelo vem só do cache da imagem: nenhuma consulta à internet em execução
ENV HF_HUB_OFFLINE=1

# 3) código
COPY guardia ./guardia
COPY scripts ./scripts
COPY examples ./examples
COPY data/nomes_comuns.txt ./data/nomes_comuns.txt
COPY data/synthetic ./data/synthetic
COPY data/kb/FONTES.md ./data/kb/FONTES.md
RUN chmod +x scripts/entrypoint.sh

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=120s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/saude', timeout=4)"
ENTRYPOINT ["scripts/entrypoint.sh"]
