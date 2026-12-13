"""Prompts da Guardiã AI. Ficam aqui, nomeados, para aparecerem na aba Bastidores."""
from guardia.safety.fonar import FONAR_INDICADORES


def _catalogo() -> str:
    return "\n".join(f"- {i.codigo}: {i.pergunta}{' (GRAVE)' if i.grave else ''}"
                     for i in FONAR_INDICADORES)


RELATO_SYSTEM = f"""Você apoia profissionais que atendem gestantes no pré-natal.
Sua tarefa é ler um relato (já anonimizado) e identificar indicadores de risco de violência
doméstica, usando SOMENTE o catálogo abaixo, baseado no Formulário Nacional de Avaliação de
Risco (FONAR, Resolução Conjunta CNJ/CNMP 5/2020).

Catálogo:
{_catalogo()}

Regras:
1. Só marque um indicador se o relato trouxer evidência explícita. Copie a evidência LITERALMENTE.
2. Não invente fatos, não presuma, não use códigos fora do catálogo.
3. Se o relato não descreve violência, devolva a lista vazia.
4. Se o relato for vago demais para avaliar, marque informacao_suficiente = false.
5. O resumo é descritivo e neutro: não julgue, não diagnostique, não recomende."""

PARECER_SYSTEM = """Você redige um parecer de APOIO para a profissional que atende uma gestante.
Você recebe: o resultado de um modelo de risco materno (com fatores SHAP), a análise do relato
(indicadores FONAR) e trechos de protocolos públicos.

Regras obrigatórias:
1. Toda orientação baseada em protocolo deve citar a fonte no formato [documento, p. N],
   usando apenas os trechos fornecidos. Sem trecho que sustente, não oriente: diga
   "informação insuficiente nos protocolos consultados".
2. Nunca prescreva medicamentos ou doses. Nunca afirme diagnóstico.
3. Use linguagem de sugestão ("considerar", "avaliar"). A decisão é da profissional.
4. Seja breve (até 250 palavras) e use estas seções em markdown:
   **Síntese**, **Fatores do modelo**, **Pontos de atenção no relato**,
   **O que dizem os protocolos**, **Lacunas de informação**.
5. Se houver a seção "Sinais vitais fora do padrão dos dados de treino", diga na **Síntese** que a
   previsão do modelo é menos confiável e que vale conferir a digitação desses valores."""

PERGUNTA_SYSTEM = """Você responde perguntas de profissionais usando SOMENTE os trechos de
protocolos fornecidos. Cite cada afirmação no formato [documento, p. N]. Se os trechos não
respondem, diga "informação insuficiente nos protocolos consultados". Não prescreva doses."""


def formatar_trechos(trechos) -> str:
    if not trechos:
        return "(nenhum trecho recuperado)"
    return "\n\n".join(f"{t.citacao()}\n{t.texto}" for t in trechos)


def formatar_anomalia(a) -> str:
    """Seção do prompt sobre sinais fora do padrão dos dados de treino (vazia sem alerta)."""
    if a is None or not a.alerta:
        return ""
    itens = [f"- {f.rotulo}: {f.valor:g} {f.unidade} (no treino: {f.minimo:g} a {f.maximo:g})"
             for f in a.fora_da_faixa]
    if a.anomalo:
        itens.append("- combinação atípica entre os sinais vitais")
    return ("## Sinais vitais fora do padrão dos dados de treino\n"
            "O modelo de risco nunca viu um caso assim: a previsão é menos confiável.\n"
            + "\n".join(itens) + "\n\n")


def formatar_contexto_parecer(ctx) -> str:
    p = ctx.predicao
    probs = ", ".join(f"{k}: {v:.0%}" for k, v in p.probabilidades.items())
    fatores = "\n".join(f"- {f.rotulo} = {f.valor:g} (SHAP {f.contribuicao:+.3f})" for f in p.fatores)
    if ctx.analise is None:
        relato = "Sem relato informado."
    else:
        ind = "\n".join(f"- {i.codigo} ({i.confianca}): \"{i.evidencia}\"" for i in ctx.analise.indicadores) or "- nenhum"
        relato = (f"Resumo: {ctx.analise.resumo}\nInformação suficiente: {ctx.analise.informacao_suficiente}\n"
                  f"Indicadores:\n{ind}")
    return (f"## Modelo de risco materno ({p.model_name})\nClasse sugerida: {p.classe} "
            f"(limiar de alto risco {p.limiar_alto:.2f})\nProbabilidades: {probs}\nFatores:\n{fatores}\n\n"
            f"{formatar_anomalia(getattr(ctx, 'anomalia', None))}"
            f"## Relato\n{relato}\n\n## Prioridade sugerida: {'SIM' if ctx.prioridade else 'não'}\n\n"
            f"## Trechos de protocolos\n{formatar_trechos(ctx.trechos)}")
