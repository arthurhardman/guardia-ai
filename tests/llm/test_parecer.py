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


def test_prompt_menciona_fora_da_faixa():
    from guardia.llm.prompts import formatar_contexto_parecer
    from guardia.ml.anomaly import AnomaliaResult, ForaDaFaixa
    anom = AnomaliaResult(anomalo=True, score=-0.05, fora_da_faixa=[
        ForaDaFaixa(rotulo="PA sistólica", valor=240, minimo=70, maximo=160, unidade="mmHg")])
    ctx = ParecerContexto(predicao=PRED, analise=None, trechos=TRECHOS, prioridade=True, anomalia=anom)
    txt = formatar_contexto_parecer(ctx)
    assert "fora do padrão dos dados de treino" in txt
    assert "PA sistólica: 240 mmHg (no treino: 70 a 160)" in txt
    assert "combinação atípica" in txt


def test_prompt_sem_alerta_nao_tem_secao():
    from guardia.llm.prompts import formatar_contexto_parecer
    ctx = ParecerContexto(predicao=PRED, analise=None, trechos=TRECHOS, prioridade=False)
    assert "fora do padrão" not in formatar_contexto_parecer(ctx)
