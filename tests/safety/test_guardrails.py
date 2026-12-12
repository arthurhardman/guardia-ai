from guardia.safety.fonar import FONAR_INDICADORES, por_codigo
from guardia.safety.guardrails import AVISO, sanitize_output


def test_removes_prescription():
    r = sanitize_output("Risco alto. Tome 250 mg de metildopa. Avaliar encaminhamento.")
    assert "250 mg" not in r.texto
    assert "Avaliar encaminhamento." in r.texto
    assert any("250 mg" in x for x in r.removidos)


def test_removes_diagnostic_statement():
    r = sanitize_output("Ela tem pré-eclâmpsia. Sugere-se aferir PA novamente.")
    assert "Ela tem pré-eclâmpsia" not in r.texto
    assert "aferir PA" in r.texto


def test_aviso_once():
    r = sanitize_output("Texto qualquer.\n\n" + AVISO)
    assert r.texto.count(AVISO) == 1
    assert r.texto.rstrip().endswith(AVISO)


def test_aviso_added():
    assert sanitize_output("Texto.").texto.endswith(AVISO)


def test_fonar_catalog():
    codigos = [i.codigo for i in FONAR_INDICADORES]
    assert len(codigos) == len(set(codigos))
    assert 12 <= len(codigos) <= 16
    assert sum(i.grave for i in FONAR_INDICADORES) >= 3
    assert por_codigo("AMEACA_ARMA").grave


def test_keeps_line_structure():
    r = sanitize_output("**Risco:** alto.\n- Aferir PA. Tome 5 mg de X.\n- Encaminhar ao pré-natal de alto risco.")
    linhas = r.texto.split("\n")
    assert linhas[0] == "**Risco:** alto."
    assert linhas[1] == "- Aferir PA."
    assert linhas[2] == "- Encaminhar ao pré-natal de alto risco."
