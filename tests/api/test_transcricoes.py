import httpx
import pytest
from fastapi.testclient import TestClient

from guardia.api.main import MAX_AUDIO, create_app
from guardia.audio import AzureSpeech
from tests.api.conftest import _deps

WAV = b"RIFF" + b"\x00" * 100


def _client(tmp_path, artifact, handler):
    d = _deps(tmp_path, artifact, kb_pdfs=False)
    d.speech = AzureSpeech("k", "brazilsouth", transport=httpx.MockTransport(handler)) if handler else None
    return TestClient(create_app(deps=d)), d


def _ok(req):
    return httpx.Response(200, json={"RecognitionStatus": "Success", "DisplayText": "Ele me empurrou."})


def _post(c, corpo=WAV):
    return c.post("/api/transcricoes", content=corpo, headers={"Content-Type": "audio/wav"})


def test_transcricao_ok(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, _ok)
    with c:
        r = _post(c)
    assert r.status_code == 200 and r.json() == {"texto": "Ele me empurrou."}


def test_audio_vazio_422(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, _ok)
    with c:
        r = _post(c, b"")
    assert r.status_code == 422 and "vazio" in r.json()["detail"][0]


def test_audio_grande_413(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, _ok)
    with c:
        r = _post(c, b"\x00" * (MAX_AUDIO + 1))
    assert r.status_code == 413 and "60 s" in r.json()["detail"][0]


def test_nomatch_422(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, lambda req: httpx.Response(200, json={"RecognitionStatus": "NoMatch"}))
    with c:
        r = _post(c)
    assert r.status_code == 422 and "Não entendi o áudio" in r.json()["detail"][0]


def test_azure_falha_424(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, lambda req: httpx.Response(429))
    with c:
        r = _post(c)
    assert r.status_code == 424 and "Azure" in r.json()["detail"][0]


def test_sem_speech_404(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, None)
    with c:
        r = _post(c)
        saude = c.get("/api/saude").json()
    assert r.status_code == 404 and "Transcrição não configurada" in r.json()["detail"][0]
    assert saude["transcricao"] is False


def test_saude_informa_transcricao(tmp_path, artifact):
    c, _ = _client(tmp_path, artifact, _ok)
    with c:
        assert c.get("/api/saude").json()["transcricao"] is True


def test_audio_nao_vai_para_auditoria(tmp_path, artifact):
    c, d = _client(tmp_path, artifact, _ok)
    with c:
        _post(c)
    assert d.audit.listar() == []


def test_transcricao_lenta_nao_trava_a_api(tmp_path, artifact):
    # O Azure demorando não pode congelar as outras rotas (o healthcheck usa /api/saude).
    import threading
    import time

    def lento(req):
        time.sleep(1.5)
        return _ok(req)

    c, _ = _client(tmp_path, artifact, lento)
    with c:
        t = threading.Thread(target=lambda: _post(c))
        t.start()
        time.sleep(0.3)  # a transcrição já começou
        t0 = time.perf_counter()
        assert c.get("/api/saude").status_code == 200
        dt = time.perf_counter() - t0
        t.join()
    assert dt < 0.8, f"/api/saude esperou {dt:.2f}s pela transcrição"
