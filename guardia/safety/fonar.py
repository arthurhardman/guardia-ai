"""Indicadores de risco baseados no Formulário Nacional de Avaliação de Risco (FONAR).

Fonte: Resolução Conjunta CNJ/CNMP nº 5/2020 e Lei 14.149/2021 (data/kb/).
`grave=True` marca fatores associados a violência potencialmente letal.
`palavras_chave` só é usado pelo analisador mock (testes e demo sem LLM).
"""
from pydantic import BaseModel


class IndicadorDef(BaseModel):
    codigo: str
    pergunta: str
    questao_fonar: str
    grave: bool
    palavras_chave: list[str]


FONAR_INDICADORES: list[IndicadorDef] = [
    IndicadorDef(codigo="AMEACA_ARMA", questao_fonar="1", grave=True,
                 pergunta="O agressor já ameaçou a vítima ou familiar com arma de fogo ou faca?",
                 palavras_chave=["arma", "revólver", "revolver", "faca", "pistola", "atirar"]),
    IndicadorDef(codigo="AMEACA", questao_fonar="1", grave=False,
                 pergunta="O agressor já ameaçou a vítima ou familiar de outra forma?",
                 palavras_chave=["ameaç", "vou te pegar", "você vai ver"]),
    IndicadorDef(codigo="AMEACA_MORTE", questao_fonar="1/4", grave=True,
                 pergunta="Houve ameaça de morte (ex.: 'se não for minha, não será de mais ninguém')?",
                 palavras_chave=["matar", "te mato", "me mata", "não será de mais ninguém", "nao sera de mais ninguem"]),
    IndicadorDef(codigo="AGRESSAO_GRAVE", questao_fonar="2", grave=True,
                 pergunta="Houve enforcamento, estrangulamento, sufocamento, queimadura, facada, tiro ou afogamento?",
                 palavras_chave=["enforc", "estrangul", "sufoc", "queim", "esfaque", "facada", "pescoço"]),
    IndicadorDef(codigo="AGRESSAO_FISICA", questao_fonar="2.1", grave=False,
                 pergunta="Houve soco, chute, tapa, empurrão ou puxão de cabelo?",
                 palavras_chave=["soco", "chute", "tapa", "empurr", "puxou meu cabelo", "bateu", "agrediu"]),
    IndicadorDef(codigo="VIOLENCIA_SEXUAL", questao_fonar="3", grave=True,
                 pergunta="O agressor já obrigou a vítima a ter relações ou atos sexuais contra a vontade?",
                 palavras_chave=["me forçou", "relação à força", "obrigou a transar", "estupr", "contra a minha vontade"]),
    IndicadorDef(codigo="CIUME_CONTROLE", questao_fonar="4", grave=False,
                 pergunta="Há ciúme excessivo ou controle (onde vai, com quem fala, que roupa usa)?",
                 palavras_chave=["ciúme", "ciume", "controla", "olha meu celular", "minha roupa"]),
    IndicadorDef(codigo="PERSEGUICAO", questao_fonar="4", grave=False,
                 pergunta="O agressor persegue, vigia ou envia mensagens de forma insistente?",
                 palavras_chave=["persegu", "vigia", "segue", "mensagens", "liga o tempo todo"]),
    IndicadorDef(codigo="ISOLAMENTO", questao_fonar="4/17", grave=False,
                 pergunta="A vítima foi proibida de ver família ou amigos, trabalhar ou estudar, ou sente-se isolada?",
                 palavras_chave=["não me deixa sair", "nao me deixa sair", "proibiu", "isolada", "não deixa eu ver"]),
    IndicadorDef(codigo="VIOLENCIA_PATRIMONIAL", questao_fonar="4/23", grave=False,
                 pergunta="Há impedimento de acesso a dinheiro, documentos ou bens, ou dependência financeira?",
                 palavras_chave=["dinheiro", "cartão", "documentos", "depend", "salário"]),
    IndicadorDef(codigo="DESCUMPRIU_MEDIDA", questao_fonar="5.1", grave=True,
                 pergunta="O agressor já descumpriu medida protetiva de urgência?",
                 palavras_chave=["descumpr", "medida protetiva"]),
    IndicadorDef(codigo="ESCALADA", questao_fonar="6", grave=True,
                 pergunta="As agressões ou ameaças ficaram mais frequentes ou graves nos últimos 12 meses?",
                 palavras_chave=["cada vez pior", "piorou", "mais frequente", "cada vez mais"]),
    IndicadorDef(codigo="ALCOOL_DROGAS", questao_fonar="7", grave=False,
                 pergunta="O agressor faz uso abusivo de álcool, drogas ou medicamentos?",
                 palavras_chave=["bêbado", "bebado", "bebe", "álcool", "alcool", "droga", "cocaína", "crack"]),
    IndicadorDef(codigo="ACESSO_ARMA", questao_fonar="11", grave=True,
                 pergunta="O agressor tem fácil acesso a arma de fogo?",
                 palavras_chave=["tem arma", "guarda uma arma", "arma em casa", "porte"]),
    IndicadorDef(codigo="SEPARACAO_RECENTE", questao_fonar="13", grave=False,
                 pergunta="A vítima terminou, tentou ou manifestou intenção de terminar a relação recentemente?",
                 palavras_chave=["separ", "terminar", "terminei", "divórcio", "divorcio", "largar ele"]),
    IndicadorDef(codigo="VIOLENCIA_GESTACAO", questao_fonar="15", grave=True,
                 pergunta="A vítima sofreu violência durante a gravidez ou até 18 meses após o parto?",
                 palavras_chave=["grávida", "gravida", "barriga", "gestação", "gravidez"]),
]

_POR_CODIGO = {i.codigo: i for i in FONAR_INDICADORES}


def por_codigo(codigo: str) -> IndicadorDef:
    return _POR_CODIGO[codigo]


def codigos_validos() -> set[str]:
    return set(_POR_CODIGO)
