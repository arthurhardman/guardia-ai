import pytest
from fastapi.testclient import TestClient

from guardia.api.main import create_app
from guardia.audit import AuditLog
from guardia.config import Settings
from guardia.graph import Deps
from guardia.llm.parecer import MockParecerWriter
from guardia.llm.relato import MockRelatoAnalyzer
from guardia.ml.predictor import RiskPredictor
from guardia.rag.store import Retriever, ingest
from tests.rag.helpers import HashEmbeddings, make_pdf

ALTO = {"idade": 34, "pa_sistolica": 158, "pa_diastolica": 104, "glicemia_mmol": 14,
        "temperatura_c": 36.9, "freq_cardiaca": 92}


def _deps(tmp_path, artifact, kb_pdfs: bool) -> Deps:
    kb = tmp_path / "kb"
    kb.mkdir()
    if kb_pdfs:
        make_pdf(kb / "manual.pdf", ["Gestante com hipertensao deve ser encaminhada ao pre-natal de alto risco."])
        make_pdf(kb / "lei.pdf", ["Mulher em situacao de violencia domestica tem direito a medida protetiva."])
        (kb / "FONTES.md").write_text(
            "| arquivo | título | contexto | órgão | url |\n|---|---|---|---|---|\n"
            "| manual.pdf | Manual | saude | MS | x |\n| lei.pdf | Lei | seguranca | CN | x |\n")
    s = Settings(_env_file=None, llm_backend="mock", kb_dir=kb, chroma_dir=tmp_path / "chroma",
                 audit_path=tmp_path / "audit" / "audit.jsonl", model_path=artifact)
    if kb_pdfs:
        ingest(kb, s, embeddings=HashEmbeddings())
    return Deps(predictor=RiskPredictor.load(artifact, 0.35), analyzer=MockRelatoAnalyzer(),
                retriever=Retriever(s, embeddings=HashEmbeddings()), writer=MockParecerWriter(),
                audit=AuditLog(s.audit_path), settings=s)


@pytest.fixture
def client(tmp_path, artifact):
    with TestClient(create_app(deps=_deps(tmp_path, artifact, kb_pdfs=True))) as c:
        yield c


@pytest.fixture
def client_sem_kb(tmp_path, artifact):
    with TestClient(create_app(deps=_deps(tmp_path, artifact, kb_pdfs=False))) as c:
        yield c
