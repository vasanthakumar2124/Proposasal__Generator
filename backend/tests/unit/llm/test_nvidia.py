from app.llm.models import MODEL_REGISTRY, TASK_MODEL_MAP


class TestNvidiaIntegration:
    def test_nvidia_registered_with_fast_model(self):
        cfg = MODEL_REGISTRY["nvidia"]
        assert cfg["default"].model == "nvidia/nemotron-3.5-super-vl-120b-a12b"
        assert cfg["fast"].model == "qwen/qwen4-35b-a3b"
        assert cfg["default"].provider == "nvidia"

    def test_medium_chain_has_nvidia_after_both_groq_tiers(self):
        chain = TASK_MODEL_MAP["medium"]
        assert ("nvidia", "default") in chain
        assert ("gemini", "default") in chain
        assert chain.index(("groq", "default")) < chain.index(("groq", "fast")) < chain.index(("nvidia", "default")) < chain.index(("gemini", "default"))

    def test_simple_chain_has_nvidia_fast(self):
        assert ("nvidia", "fast") in TASK_MODEL_MAP["simple"]
        assert ("gemini", "default") in TASK_MODEL_MAP["simple"]

    def test_groq_passes_reasoning_effort_cap_for_reasoning_models(self, monkeypatch):
        from app.llm import client as client_mod
        import groq as groq_mod

        captured = []

        class FakeChoice:
            finish_reason = "stop"
            class FakeMessage:
                content = '{"ok": true}'
            message = FakeMessage()

        class FakeResponse:
            choices = [FakeChoice()]
            usage = None

        class FakeCompletions:
            def create(self, **kwargs):
                captured.append(kwargs)
                return FakeResponse()

        class FakeChat:
            completions = FakeCompletions()

        class FakeGroq:
            def __init__(self, api_key=None):
                pass
            chat = FakeChat()

        monkeypatch.setattr(groq_mod, "Groq", FakeGroq)
        c = client_mod.LLMClient()
        c._call_groq("openai/gpt-oss-120b", "prompt", 512, 0.3)
        c._call_groq("qwen/qwen3.8-27b", "prompt", 512, 0.3)
        assert captured[0]["extra_body"] == {"reasoning_effort": "low"}
        assert captured[1]["extra_body"] == {"reasoning_effort": "none"}

    def test_nvidia_call_raises_on_empty_content(self, monkeypatch):
        from app.llm import client as client_mod
        from app.config.settings import settings

        class FakeChoice:
            finish_reason = "length"
            class FakeMessage:
                content = None
            message = FakeMessage()

        class FakeResponse:
            choices = [FakeChoice()]

        class FakeCompletions:
            def create(self, **kwargs):
                return FakeResponse()

        class FakeChat:
            completions = FakeCompletions()

        class FakeOpenAI:
            def __init__(self, api_key=None, base_url=None, timeout=None):
                pass

            chat = FakeChat()

        import openai as openai_mod

        monkeypatch.setattr(openai_mod, "OpenAI", FakeOpenAI)
        import pytest

        c = client_mod.LLMClient()
        with pytest.raises(RuntimeError, match="no content"):
            c._call_nvidia("meta/llama-3.3-70b-instruct", "prompt", 10, 0.3)

    def test_writer_provider_chain_prioritizes_fast_models_with_fallbacks(self):
        from app.llm.models import WRITER_PROVIDER_CHAIN, RFP_PROVIDER_CHAIN

        assert WRITER_PROVIDER_CHAIN[0][0] in ("groq", "nvidia")
        assert WRITER_PROVIDER_CHAIN.index(("groq", "default")) < WRITER_PROVIDER_CHAIN.index(("gemini", "default"))
        assert WRITER_PROVIDER_CHAIN.index(("nvidia", "default")) < WRITER_PROVIDER_CHAIN.index(("gemini", "default"))
        assert RFP_PROVIDER_CHAIN[0][0] in ("groq", "nvidia")
        assert ("gemini", "default") in WRITER_PROVIDER_CHAIN

    def test_nvidia_disables_thinking_for_nemotron_and_qwen(self, monkeypatch):
        from app.llm import client as client_mod
        import openai as openai_mod

        captured = []

        class FakeChoice:
            finish_reason = "stop"
            class FakeMessage:
                content = '{"ok": true}'
            message = FakeMessage()

        class FakeResponse:
            choices = [FakeChoice()]
            usage = None

        class FakeCompletions:
            def create(self, **kwargs):
                captured.append(kwargs)
                return FakeResponse()

        class FakeChat:
            completions = FakeCompletions()

        class FakeOpenAI:
            def __init__(self, api_key=None, base_url=None, timeout=None, max_retries=None):
                pass
            chat = FakeChat()

        monkeypatch.setattr(openai_mod, "OpenAI", FakeOpenAI)
        c = client_mod.LLMClient()
        c._call_nvidia("nvidia/nemotron-3.5-super-vl-120b-a12b", "prompt", 1024, 0.3)
        c._call_nvidia("qwen/qwen4-35b-a3b", "prompt", 1024, 0.3)
        assert captured[0]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
        assert captured[1]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
