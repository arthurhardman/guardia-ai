"""Trilha de auditoria: um JSON por linha (JSONL), só acrescentando (append-only).

Dois tipos de evento:
- "analise": o que entrou (anonimizado), o que cada etapa produziu e a configuração usada;
- "decisao": o que a profissional decidiu, ligado à análise pelo id.
"""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Decisao(BaseModel):
    acao: Literal["aceitar", "ajustar", "descartar"]
    classe_final: str
    indicadores_finais: list[str]
    justificativa: str = Field(min_length=10)
    profissional: str = Field(min_length=1)


class AuditLog:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _append(self, ev: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False, default=str) + "\n")

    @staticmethod
    def _agora() -> str:
        return datetime.now(timezone.utc).isoformat()

    def registrar_analise(self, reg: dict) -> str:
        aid = str(uuid.uuid4())
        self._append({"id": aid, "ts": self._agora(), "tipo": "analise", **reg})
        return aid

    def registrar_decisao(self, analise_id: str, decisao: Decisao) -> None:
        if not any(e["tipo"] == "analise" and e["id"] == analise_id for e in self.listar()):
            raise KeyError(f"análise {analise_id} não encontrada na auditoria")
        self._append({"id": str(uuid.uuid4()), "ts": self._agora(), "tipo": "decisao",
                      "analise_id": analise_id, **decisao.model_dump()})

    def listar(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]

    def taxa_correcao(self) -> float:
        """Fração das decisões em que a profissional divergiu da sugestão da IA
        (classe diferente, indicadores diferentes ou análise descartada)."""
        evs = self.listar()
        analises = {e["id"]: e for e in evs if e["tipo"] == "analise"}
        # Vale a última decisão registrada para cada análise.
        decisoes = list({e["analise_id"]: e for e in evs if e["tipo"] == "decisao"}.values())
        if not decisoes:
            return 0.0
        corrigidas = 0
        for d in decisoes:
            a = analises.get(d["analise_id"], {})
            if (d["acao"] == "descartar"
                    or d["classe_final"] != a.get("classe_sugerida")
                    or set(d["indicadores_finais"]) != set(a.get("indicadores_sugeridos", []))):
                corrigidas += 1
        return corrigidas / len(decisoes)
