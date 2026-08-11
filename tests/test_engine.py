from pathlib import Path

import httpx

from local_ai.engine import LocalMicroGPTEngine, OllamaEngine, get_engine

ROOT = Path(__file__).resolve().parent.parent


def test_local_engine_generates_text():
    engine = LocalMicroGPTEngine(
        checkpoint=ROOT / "checkpoints" / "microgpt.pt",
        vocab=ROOT / "checkpoints" / "vocab.json",
    )
    output = engine.generate("Planet-Earth", max_new_tokens=20)
    assert isinstance(output, str)
    assert output.startswith("Planet-Earth")
    assert len(output) > len("Planet-Earth")


def test_ollama_engine_generate(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"response": "risposta finta"}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return FakeResponse()

    monkeypatch.setattr(httpx, "post", fake_post)

    engine = OllamaEngine(host="http://localhost:11434", model="llama3.2")
    result = engine.generate("Ciao", max_new_tokens=50)

    assert result == "risposta finta"
    assert captured["url"] == "http://localhost:11434/api/generate"
    assert captured["json"]["model"] == "llama3.2"
    assert captured["json"]["prompt"] == "Ciao"
    assert captured["json"]["options"]["num_predict"] == 50


def test_ollama_engine_raises_helpful_error_when_unreachable(monkeypatch):
    def fake_post(url, json, timeout):
        raise httpx.ConnectError("connection refused", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)

    engine = OllamaEngine(host="http://localhost:11434", model="llama3.2")
    try:
        engine.generate("Ciao")
        assert False, "doveva sollevare RuntimeError"
    except RuntimeError as exc:
        assert "ollama serve" in str(exc)


def test_get_engine_auto_falls_back_to_microgpt_when_ollama_unreachable(monkeypatch):
    monkeypatch.setenv("AI_ENGINE", "auto")
    monkeypatch.setattr("local_ai.engine._ollama_reachable", lambda host, timeout=0.5: False)

    engine = get_engine()

    assert isinstance(engine, LocalMicroGPTEngine)


def test_get_engine_auto_uses_ollama_when_reachable(monkeypatch):
    monkeypatch.setenv("AI_ENGINE", "auto")
    monkeypatch.setattr("local_ai.engine._ollama_reachable", lambda host, timeout=0.5: True)

    engine = get_engine()

    assert isinstance(engine, OllamaEngine)
