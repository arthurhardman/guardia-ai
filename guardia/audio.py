"""Transcrição do relato ditado, com o Azure Speech (REST de áudio curto, até 60 s).

Usamos a REST em vez do SDK: o SDK precisa de bibliotecas nativas na imagem Docker, e o
plano gratuito F0 só aceita áudio curto de qualquer jeito. O áudio não é guardado.
"""
import httpx

from guardia.config import Settings


class AudioNaoEntendido(Exception):
    """O Speech não reconheceu fala no áudio (silêncio, ruído ou fala inaudível)."""


class AzureSpeech:
    def __init__(self, key: str, region: str, transport: httpx.BaseTransport | None = None,
                 timeout: float = 30):
        self._url = (f"https://{region}.stt.speech.microsoft.com"
                     "/speech/recognition/conversation/cognitiveservices/v1")
        self._client = httpx.Client(transport=transport, timeout=timeout,
                                    headers={"Ocp-Apim-Subscription-Key": key})

    def transcrever(self, wav: bytes) -> str:
        """WAV PCM 16 kHz mono → texto em português."""
        try:
            r = self._client.post(self._url, content=wav, params={"language": "pt-BR"},
                                  headers={"Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000"})
            r.raise_for_status()
        except httpx.HTTPError as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            raise RuntimeError(f"Azure Speech indisponível ({type(e).__name__}"
                               + (f" {status}" if status else "") + ")") from e
        corpo = r.json()
        status = corpo.get("RecognitionStatus")
        if status == "Success":
            return corpo.get("DisplayText", "")
        if status in ("NoMatch", "InitialSilenceTimeout", "BabbleTimeout"):
            raise AudioNaoEntendido(status)
        raise RuntimeError(f"Azure Speech devolveu {status}")


def build_speech(s: Settings) -> AzureSpeech | None:
    if s.azure_speech_key is None or not s.azure_speech_region:
        return None
    return AzureSpeech(s.azure_speech_key.get_secret_value(), s.azure_speech_region)
