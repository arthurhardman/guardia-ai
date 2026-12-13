from guardia.config import Settings


def test_defaults():
    s = Settings(_env_file=None)
    assert s.llm_model == "claude-haiku-5-5"
    assert s.high_risk_threshold == 0.35
    assert s.llm_backend == "claude"


def test_env_override(monkeypatch):
    monkeypatch.setenv("GUARDIA_RAG_TOP_K", "7")
    assert Settings(_env_file=None).rag_top_k == 7


def test_api_key_read_without_prefix(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-abc")
    s = Settings(_env_file=None)
    assert s.anthropic_api_key.get_secret_value() == "sk-abc"


def test_public_dict_hides_key():
    s = Settings(_env_file=None, anthropic_api_key="sk-x")
    pub = s.public_dict()
    assert "sk-x" not in str(pub)
    assert pub["llm_model"] == "claude-haiku-5-5"


def test_public_dict_sem_chaves_azure():
    s = Settings(_env_file=None, azure_language_key="lang-segredo", azure_speech_key="speech-segredo")
    pub = s.public_dict()
    assert "lang-segredo" not in str(pub) and "speech-segredo" not in str(pub)
    assert pub["azure_language_key_definida"] is True
    assert pub["azure_speech_key_definida"] is True
    assert "azure_language_key" not in pub and "azure_speech_key" not in pub
