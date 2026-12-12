import json

import pytest
from pydantic import ValidationError

from guardia.audit import AuditLog, Decisao


def _analise(log, classe="high risk", ind=("AMEACA",)):
    return log.registrar_analise({"classe_sugerida": classe, "indicadores_sugeridos": list(ind)})


def _dec(acao, classe, ind=("AMEACA",)):
    return Decisao(acao=acao, classe_final=classe, indicadores_finais=list(ind),
                   justificativa="Conferido em consulta.", profissional="Enf. Teste")


def test_accept_gives_zero_correction(tmp_path):
    log = AuditLog(tmp_path / "a" / "audit.jsonl")
    aid = _analise(log)
    log.registrar_decisao(aid, _dec("aceitar", "high risk"))
    assert log.taxa_correcao() == 0.0


def test_changed_class_counts_as_correction(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    a1, a2 = _analise(log), _analise(log)
    log.registrar_decisao(a1, _dec("aceitar", "high risk"))
    log.registrar_decisao(a2, _dec("ajustar", "mid risk"))
    assert log.taxa_correcao() == 0.5


def test_changed_indicators_and_discard_count(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    a1, a2 = _analise(log), _analise(log)
    log.registrar_decisao(a1, _dec("ajustar", "high risk", ind=("AMEACA", "ISOLAMENTO")))
    log.registrar_decisao(a2, _dec("descartar", "high risk"))
    assert log.taxa_correcao() == 1.0


def test_no_decisions_rate_zero(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    _analise(log)
    assert log.taxa_correcao() == 0.0


def test_short_justification_rejected():
    with pytest.raises(ValidationError):
        Decisao(acao="aceitar", classe_final="low risk", indicadores_finais=[],
                justificativa="ok", profissional="X")


def test_decision_for_unknown_analysis_rejected(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    with pytest.raises(KeyError):
        log.registrar_decisao("nao-existe", _dec("aceitar", "low risk"))


def test_one_json_per_line(tmp_path):
    p = tmp_path / "audit.jsonl"
    log = AuditLog(p)
    aid = _analise(log)
    log.registrar_decisao(aid, _dec("aceitar", "high risk"))
    linhas = p.read_text().splitlines()
    assert len(linhas) == 2
    evs = [json.loads(l) for l in linhas]
    assert evs[0]["tipo"] == "analise" and evs[0]["id"] == aid and "ts" in evs[0]
    assert evs[1]["tipo"] == "decisao" and evs[1]["analise_id"] == aid
