"""Lê os PDFs de GUARDIA_KB_DIR e (re)cria o índice no ChromaDB.

Uso: python scripts/ingest.py
"""
import time

from guardia.config import get_settings
from guardia.rag.store import ingest


def main() -> None:
    s = get_settings()
    t0 = time.perf_counter()
    rep = ingest(s.kb_dir, s)
    print(f"{rep.arquivos} arquivos → {rep.trechos} trechos em {s.chroma_dir}/ "
          f"({time.perf_counter() - t0:.0f}s)")


if __name__ == "__main__":
    main()
