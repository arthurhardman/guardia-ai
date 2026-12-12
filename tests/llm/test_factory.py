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
