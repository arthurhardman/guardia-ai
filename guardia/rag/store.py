"""RAG: ingestão de PDFs no ChromaDB e recuperação de trechos com documento e página."""
import re
from dataclasses import dataclass
from pathlib import Path

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from guardia.config import Settings
from guardia.llm.schemas import Trecho

COLECAO = "guardia_kb"


@dataclass
class IngestReport:
    arquivos: int
    trechos: int


def _embeddings_padrao(s: Settings) -> Embeddings:
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name=s.embedding_model,
                                 encode_kwargs={"normalize_embeddings": True})


def nomes_amigaveis(kb_dir: Path) -> dict[str, str]:
    """Lê a tabela de data/kb/FONTES.md: | arquivo | título | órgão | url |."""
    f = Path(kb_dir) / "FONTES.md"
    if not f.exists():
        return {}
    nomes = {}
    for linha in f.read_text(encoding="utf-8").splitlines():
        cols = [c.strip() for c in linha.strip().strip("|").split("|")]
        if len(cols) >= 2 and cols[0].lower().endswith(".pdf"):
            nomes[cols[0]] = cols[1]
    return nomes


def _store(s: Settings, emb: Embeddings) -> Chroma:
    client = chromadb.PersistentClient(path=str(s.chroma_dir),
                                       settings=chromadb.Settings(anonymized_telemetry=False))
    return Chroma(client=client, collection_name=COLECAO, embedding_function=emb,
                  collection_metadata={"hnsw:space": "cosine"})


def ingest(kb_dir: Path, s: Settings, embeddings: Embeddings | None = None) -> IngestReport:
    emb = embeddings or _embeddings_padrao(s)
    nomes = nomes_amigaveis(kb_dir)
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    docs: list[Document] = []
    pdfs = sorted(Path(kb_dir).glob("*.pdf"))
    for pdf in pdfs:
        doc_nome = nomes.get(pdf.name, pdf.stem)
        for num, page in enumerate(PdfReader(pdf).pages, start=1):
            texto = re.sub(r"[ \t]+", " ", page.extract_text() or "").strip()
            for chunk in splitter.split_text(texto):
                docs.append(Document(page_content=chunk,
                                     metadata={"arquivo": pdf.name, "pagina": num, "doc": doc_nome}))
    store = _store(s, emb)
    store.delete_collection()          # recria do zero: reingestão não duplica
    store = _store(s, emb)
    for i in range(0, len(docs), 256):  # lotes, para não estourar memória
        store.add_documents(docs[i:i + 256])
    return IngestReport(arquivos=len(pdfs), trechos=len(docs))


class Retriever:
    def __init__(self, s: Settings, embeddings: Embeddings | None = None):
        self.s = s
        self._store = _store(s, embeddings or _embeddings_padrao(s))

    def total(self) -> int:
        return self._store._collection.count()

    def vazio(self) -> bool:
        return self.total() == 0

    def buscar(self, consulta: str, k: int | None = None) -> list[Trecho]:
        if self.vazio():
            return []
        res = self._store.similarity_search_with_relevance_scores(consulta, k=k or self.s.rag_top_k)
        return [Trecho(doc=d.metadata["doc"], arquivo=d.metadata["arquivo"],
                       pagina=int(d.metadata["pagina"]), texto=d.page_content,
                       score=max(0.0, min(1.0, float(sc))))
                for d, sc in res]
