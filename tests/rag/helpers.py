"""Utilitários de teste do RAG (não fazem parte da aplicação)."""
import hashlib
import math
import re
from pathlib import Path

from fpdf import FPDF
from langchain_core.embeddings import Embeddings


class HashEmbeddings(Embeddings):
    """Bag-of-words com hashing (dim 256): similaridade real por palavras, sem baixar modelo."""

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * 256
        for w in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 256] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


def make_pdf(path: Path, pages: list[str]) -> None:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for text in pages:
        pdf.add_page()
        pdf.multi_cell(0, 8, text)
    pdf.output(str(path))
