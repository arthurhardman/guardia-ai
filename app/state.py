"""Estado compartilhado entre as páginas do Streamlit."""
import json
import sys
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from guardia.config import Settings  # noqa: E402
from guardia.graph import Deps  # noqa: E402
from guardia.safety.guardrails import AVISO  # noqa: E402

CLASSE_PT = {"low risk": "Baixo risco", "mid risk": "Risco médio", "high risk": "Alto risco"}


def settings() -> Settings:
    return Settings()


@st.cache_resource(show_spinner="Carregando modelo, embeddings e índice…")
def _deps(config_json: str) -> Deps:
    return Deps.from_settings(Settings())


def get_deps() -> Deps:
    """Um conjunto de dependências por configuração (trocar o .env recarrega)."""
    return _deps(json.dumps(settings().public_dict(), sort_keys=True))


def aviso() -> None:
    st.warning(AVISO, icon="⚠️")


def ultima():
    return st.session_state.get("ultima")
