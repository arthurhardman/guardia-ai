import httpx
import pytest

from guardia.audio import AudioNaoEntendido, AzureSpeech, build_speech
from guardia.config import Settings


def _speech(handler) -> AzureSpeech:
    return AzureSpeech("chave-teste", "brazilsouth", transport=httpx.MockTransport(handler))


def test_transcreve_sucesso():
    sp = _speech(lambda req: httpx.Response(200, json={"RecognitionStatus": "Success",
                                                        "DisplayText": "Ele me empurrou ontem."}))
    assert sp.transcrever(b"RIFF...") == "Ele me empurrou ontem."


def test_pedido_regiao_idioma_cabecalhos():
    pedidos = []

    def handler(req):
        pedidos.append(req)
        return httpx.Response(200, json={"RecognitionStatus": "Success", "DisplayText": "oi"})

    _speech(handler).transcrever(b"wav-bytes")
    req = pedidos[0]
    assert req.url.host == "brazilsouth.stt.speech.microsoft.com"
    assert req.url.path == "/speech/recognition/conversation/cognitiveservices/v1"
    assert req.url.params["language"] == "pt-BR"
    assert req.headers["Ocp-Apim-Subscription-Key"] == "chave-teste"
    assert req.headers["Content-Type"] == "audio/wav; codecs=audio/pcm; samplerate=16000"
    assert req.content == b"wav-bytes"


@pytest.mark.parametrize("status", ["NoMatch", "InitialSilenceTimeout"])
def test_nomatch_vira_audio_nao_entendido(status):
    sp = _speech(lambda req: httpx.Response(200, json={"RecognitionStatus": status}))
    with pytest.raises(AudioNaoEntendido):
        sp.transcrever(b"x")


def test_http_erro_vira_runtimeerror():
    sp = _speech(lambda req: httpx.Response(401))
    with pytest.raises(RuntimeError):
        sp.transcrever(b"x")


def test_build_speech():
    assert build_speech(Settings(_env_file=None)) is None
    assert build_speech(Settings(_env_file=None, azure_speech_key="k")) is None  # sem região
    assert isinstance(build_speech(Settings(_env_file=None, azure_speech_key="k", azure_speech_region="brazilsouth")),
                      AzureSpeech)
