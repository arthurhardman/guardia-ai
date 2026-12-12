#!/bin/sh
# Na primeira subida (volume do Chroma vazio) indexa os PDFs; depois sobe o Streamlit.
set -e
if python -c "from guardia.config import get_settings as g; from guardia.rag.store import Retriever as R; import sys; sys.exit(0 if R(g()).vazio() else 1)"; then
  if ls data/kb/*.pdf >/dev/null 2>&1; then
    echo "[entrypoint] índice vazio — rodando ingestão dos PDFs de data/kb/"
    python scripts/ingest.py
  else
    echo "[entrypoint] AVISO: sem PDFs em data/kb/ — o RAG ficará vazio"
  fi
else
  echo "[entrypoint] índice já existe — pulando ingestão"
fi
exec streamlit run app/Atendimento.py --server.address 0.0.0.0 --server.port 8501 --server.headless true
