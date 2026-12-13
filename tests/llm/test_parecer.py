from guardia.llm.parecer import MockParecerWriter, ParecerContexto
from guardia.llm.schemas import AnaliseRelato, Trecho
from guardia.ml.predictor import Fator, RiskPrediction

PRED = RiskPrediction(classe="high risk", probabilidades={"low risk": .1, "mid risk": .2, "high risk": .7},
                      limiar_alto=.35, model_name="RandomForest",
                      fatores=[Fator(feature="BS", rotulo="Glicemia", valor=14, contribuicao=.3)])
TRECHOS = [Trecho(doc="Manual de Gestação de Alto Risco", arquivo="m.pdf", pagina=42,
                  texto="Gestantes com PA ≥ 140/90 devem ser encaminhadas.", score=.8)]


def test_mock_parecer_cites_sources():
    ctx = ParecerContexto(predicao=PRED, analise=None, trechos=TRECHOS, prioridade=True)
    w = MockParecerWriter()
    out = w.escrever(ctx)
    assert "[Manual de Gestação de Alto Risco, p. 42]" in out
    assert "Glicemia" in w.ultimo_prompt


def test_mock_answer_question_cites_sources():
    out = MockParecerWriter().responder("Quando encaminhar?", TRECHOS)
    assert "[Manual de Gestação de Alto Risco, p. 42]" in out


def test_answer_without_sources_says_insufficient():
    out = MockParecerWriter().responder("Quando encaminhar?", [])
    assert "informação insuficiente" in out.lower()


def test_llm_reply_without_text_is_an_error():
    # Resposta só com bloco de raciocínio (limite de tokens estourado) não pode virar parecer em branco.
    import pytest
    from langchain_core.messages import AIMessage
    from guardia.llm.parecer import LLMParecerWriter

    class SoRaciocinio:
        def invoke(self, _msgs):
            return AIMessage(content=[{"type": "thinking", "thinking": "...", "signature": "x"}],
                             response_metadata={"stop_reason": "max_tokens"})

    ctx = ParecerContexto(predicao=PRED, analise=None, trechos=TRECHOS, prioridade=True)
    with pytest.raises(RuntimeError, match="sem texto"):
        LLMParecerWriter(SoRaciocinio()).escrever(ctx)
