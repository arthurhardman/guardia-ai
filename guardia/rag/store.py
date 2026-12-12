"""RAG: ingestão de PDFs no ChromaDB e recuperação de trechos com documento e página."""
import os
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


def _modelo_em_cache(nome: str) -> bool:
    from huggingface_hub import snapshot_download
    try:
        snapshot_download(nome, local_files_only=True)
        return True
    except Exception:
        return False


def _preparar_hf(nome: str) -> None:
    """Com o modelo já baixado, carrega só do cache. Sem isso, o Hugging Face consulta a
    internet a cada carga e, numa rede lenta, a leitura fica pendurada sem timeout."""
    if _modelo_em_cache(nome):
        os.environ["HF_HUB_OFFLINE"] = "1"


def _embeddings_padrao(s: Settings) -> Embeddings:
    _preparar_hf(s.embedding_model)
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name=s.embedding_model,
                                 encode_kwargs={"normalize_embeddings": True})


def fontes(kb_dir: Path) -> dict[str, dict]:
    """Lê a tabela de data/kb/FONTES.md (colunas: arquivo, título, contexto, ...).

    Devolve {arquivo: {"titulo": ..., "contexto": "saude"|"seguranca"|"geral"}}.
    """
    f = Path(kb_dir) / "FONTES.md"
    if not f.exists():
        return {}
    cab, out = None, {}
    for linha in f.read_text(encoding="utf-8").splitlines():
        if not linha.strip().startswith("|"):
            continue
        cols = [c.strip() for c in linha.strip().strip("|").split("|")]
        if cab is None:
            cab = [c.lower() for c in cols]
            continue
        if cols[0].lower().endswith(".pdf"):
            row = dict(zip(cab, cols))
            out[cols[0]] = {"titulo": row.get("título") or row.get("titulo") or Path(cols[0]).stem,
                            "contexto": row.get("contexto") or "geral"}
    return out


def _store(s: Settings, emb: Embeddings) -> Chroma:
    client = chromadb.PersistentClient(path=str(s.chroma_dir),
                                       settings=chromadb.Settings(anonymized_telemetry=False))
    return Chroma(client=client, collection_name=COLECAO, embedding_function=emb,
                  collection_metadata={"hnsw:space": "cosine"})


def ingest(kb_dir: Path, s: Settings, embeddings: Embeddings | None = None) -> IngestReport:
    emb = embeddings or _embeddings_padrao(s)
    meta = fontes(kb_dir)
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    docs: list[Document] = []
    pdfs = sorted(Path(kb_dir).glob("*.pdf"))
    for pdf in pdfs:
        info = meta.get(pdf.name, {"titulo": pdf.stem, "contexto": "geral"})
        for num, page in enumerate(PdfReader(pdf).pages, start=1):
            texto = re.sub(r"[ \t]+", " ", page.extract_text() or "").strip()
            for chunk in splitter.split_text(texto):
                docs.append(Document(page_content=chunk,
                                     metadata={"arquivo": pdf.name, "pagina": num,
                                               "doc": info["titulo"], "contexto": info["contexto"]}))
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

    def buscar(self, consulta: str, k: int | None = None, contexto: str | None = None) -> list[Trecho]:
        """Busca os k trechos mais parecidos. `contexto` filtra por saude/seguranca
        (documentos "geral" entram em qualquer filtro)."""
        if self.vazio():
            return []
        filtro = {"contexto": {"$in": [contexto, "geral"]}} if contexto else None
        res = self._store.similarity_search_with_relevance_scores(
            consulta, k=k or self.s.rag_top_k, filter=filtro)
        return [Trecho(doc=d.metadata["doc"], arquivo=d.metadata["arquivo"],
                       pagina=int(d.metadata["pagina"]), texto=d.page_content,
                       score=max(0.0, min(1.0, float(sc))))
                for d, sc in res]
