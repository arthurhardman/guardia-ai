from guardia.llm.relato import LLMRelatoAnalyzer, MockRelatoAnalyzer
from guardia.llm.schemas import AnaliseRelato, IndicadorEncontrado


class FakeStructuredChat:
    """Imita chat.with_structured_output(...).invoke(...) sem rede."""

    def __init__(self, resposta: AnaliseRelato):
        self.resposta = resposta
        self.recebido = None

    def with_structured_output(self, schema):
        assert schema is AnaliseRelato
        return self

    def invoke(self, messages):
        self.recebido = messages
        return self.resposta


RELATO = "Ele apontou uma arma para mim ontem e disse que vai me matar."


def test_mock_finds_weapon_threat():
    a = MockRelatoAnalyzer().analisar(RELATO)
    codigos = {i.codigo for i in a.indicadores}
    assert "AMEACA_ARMA" in codigos and "AMEACA_MORTE" in codigos
    assert all(i.evidencia in RELATO for i in a.indicadores)


def test_mock_no_violence():
    a = MockRelatoAnalyzer().analisar("Estou com enjoo e dor nas costas.")
    assert a.indicadores == []


def test_llm_analyzer_drops_hallucinated_evidence_and_unknown_codes():
    resposta = AnaliseRelato(resumo="r", informacao_suficiente=True, indicadores=[
        IndicadorEncontrado(codigo="AMEACA_ARMA", evidencia="apontou uma arma", confianca="alta"),
        IndicadorEncontrado(codigo="AGRESSAO_GRAVE", evidencia="tentou me enforcar", confianca="alta"),
        IndicadorEncontrado(codigo="INVENTADO", evidencia="arma", confianca="baixa"),
    ])
    chat = FakeStructuredChat(resposta)
    a = LLMRelatoAnalyzer(chat).analisar(RELATO)
    assert [i.codigo for i in a.indicadores] == ["AMEACA_ARMA"]
    assert RELATO in str(chat.recebido)
    assert "AMEACA_ARMA" in LLMRelatoAnalyzer(chat).system_prompt
