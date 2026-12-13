import pytest
from langchain_anthropic import ChatAnthropic

from guardia.config import Settings
from guardia.llm.factory import build_components, get_chat_model
from guardia.llm.parecer import MockParecerWriter
from guardia.llm.relato import MockRelatoAnalyzer


def test_claude_model_built_without_network():
    s = Settings(_env_file=None, anthropic_api_key="sk-test")
    chat = get_chat_model(s)
    assert isinstance(chat, ChatAnthropic)
    assert chat.model == "claude-haiku-5-5"


def test_claude_without_key_fails_clearly():
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        get_chat_model(Settings(_env_file=None, anthropic_api_key=None))


def test_mock_components():
    a, w = build_components(Settings(_env_file=None, llm_backend="mock"))
    assert isinstance(a, MockRelatoAnalyzer) and isinstance(w, MockParecerWriter)


def test_claude_request_has_no_temperature():
    # O claude-haiku-5-5 recusa `temperature` (erro 400); o pedido não pode enviá-la.
    from langchain_core.messages import HumanMessage
    chat = get_chat_model(Settings(_env_file=None, anthropic_api_key="sk-test", llm_temperature=0.2))
    payload = chat._get_request_payload([HumanMessage("oi")])
    assert "temperature" not in str(payload)


def test_claude_request_disables_extended_thinking():
    # Com o raciocínio ligado, o haiku gastava os 1500 tokens pensando e o parecer saía vazio.
    from langchain_core.messages import HumanMessage
    chat = get_chat_model(Settings(_env_file=None, anthropic_api_key="sk-test"))
    payload = chat._get_request_payload([HumanMessage("oi")])
    assert payload.get("thinking") == {"type": "disabled"}
