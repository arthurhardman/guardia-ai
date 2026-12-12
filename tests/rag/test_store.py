import pytest

from guardia.config import Settings
from guardia.rag.store import Retriever, ingest
from tests.rag.helpers import HashEmbeddings, make_pdf


@pytest.fixture
def kb(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    make_pdf(kb / "lei.pdf", ["Disposicoes gerais sobre a rede de atendimento.",
                              "O juiz pode conceder medida protetiva de urgencia a ofendida."])
    make_pdf(kb / "manual.pdf", ["A pre-eclampsia exige encaminhamento ao pre-natal de alto risco."])
    (kb / "FONTES.md").write_text(
        "| arquivo | título | contexto | órgão | url |\n|---|---|---|---|---|\n"
        "| lei.pdf | Lei de Teste | seguranca | Congresso | http://x |\n")
    return kb


@pytest.fixture
def settings(tmp_path, kb):
    return Settings(_env_file=None, kb_dir=kb, chroma_dir=tmp_path / "chroma", rag_top_k=2)


def test_ingest_counts(settings):
    rep = ingest(settings.kb_dir, settings, embeddings=HashEmbeddings())
    assert rep.arquivos == 2
    assert rep.trechos >= 3


def test_retrieves_right_page_and_friendly_name(settings):
    ingest(settings.kb_dir, settings, embeddings=HashEmbeddings())
    r = Retriever(settings, embeddings=HashEmbeddings())
    top = r.buscar("medida protetiva de urgencia")[0]
    assert top.arquivo == "lei.pdf" and top.pagina == 2
    assert top.doc == "Lei de Teste"
    assert 0 <= top.score <= 1


def test_name_falls_back_to_filename(settings):
    ingest(settings.kb_dir, settings, embeddings=HashEmbeddings())
    top = Retriever(settings, embeddings=HashEmbeddings()).buscar("pre-eclampsia alto risco")[0]
    assert top.arquivo == "manual.pdf" and top.doc == "manual"


def test_reingest_does_not_duplicate(settings):
    a = ingest(settings.kb_dir, settings, embeddings=HashEmbeddings()).trechos
    ingest(settings.kb_dir, settings, embeddings=HashEmbeddings())
    r = Retriever(settings, embeddings=HashEmbeddings())
    assert r.total() == a


def test_empty_index(tmp_path):
    s = Settings(_env_file=None, chroma_dir=tmp_path / "vazio")
    r = Retriever(s, embeddings=HashEmbeddings())
    assert r.vazio() is True
    assert r.buscar("qualquer coisa") == []


def test_filter_by_context(settings):
    ingest(settings.kb_dir, settings, embeddings=HashEmbeddings())
    r = Retriever(settings, embeddings=HashEmbeddings())
    seg = r.buscar("medida protetiva", contexto="seguranca")
    assert "lei.pdf" in {t.arquivo for t in seg}
    # manual.pdf não está no FONTES.md → contexto "geral", entra em qualquer filtro
    sau = r.buscar("medida protetiva", contexto="saude", k=5)
    assert {t.arquivo for t in sau} == {"manual.pdf"}  # lei.pdf (seguranca) fica de fora


def test_cached_embedding_model_loads_offline(monkeypatch, tmp_path):
    """Modelo já no cache: nada de checagem na internet (uma rede lenta travava a análise)."""
    from guardia.rag import store
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.setattr(store, "_modelo_em_cache", lambda nome: True)
    store._preparar_hf("qualquer/modelo")
    import os
    assert os.environ["HF_HUB_OFFLINE"] == "1"


def test_missing_embedding_model_keeps_online(monkeypatch):
    from guardia.rag import store
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.setattr(store, "_modelo_em_cache", lambda nome: False)
    store._preparar_hf("qualquer/modelo")
    import os
    assert "HF_HUB_OFFLINE" not in os.environ
