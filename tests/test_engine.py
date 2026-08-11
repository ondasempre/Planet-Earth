from pathlib import Path

import httpx

from local_ai.engine import LocalMicroGPTEngine, OllamaEngine

ROOT = Path(__file__).resolve().parent.parent


def test_local_engine_generates_text():
    engine = LocalMicroGPTEngine(
        checkpoint=ROOT / "checkpoints" / "microgpt.pt",
        vocab=ROOT / "checkpoints" / "vocab.json",
    )
    output = engine.generate("Planet-Earth", max_new_tokens=20)
    assert isinstance(output, str)
    assert len(output) > 0


def test_local_engine_returns_only_the_continuation():
    """Il contratto di InferenceEngine: la risposta non ripete il prompt."""

    engine = LocalMicroGPTEngine(
        checkpoint=ROOT / "checkpoints" / "microgpt.pt",
        vocab=ROOT / "checkpoints" / "vocab.json",
    )
    output = engine.generate("Planet-Earth", max_new_tokens=20)

    assert not output.startswith("Planet-Earth")
    assert len(output) == 20


def test_ollama_engine_calls_local_ollama_api(monkeypatch):
    captured = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return httpx.Response(200, json={"response": "risposta generata"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)

    engine = OllamaEngine(model="llama3.2", host="http://localhost:11434")
    output = engine.generate("Ciao", max_new_tokens=50)

    assert output == "risposta generata"
    assert captured["url"] == "http://localhost:11434/api/generate"
    assert captured["json"]["model"] == "llama3.2"
    assert captured["json"]["prompt"] == "Ciao"
    assert captured["json"]["options"]["num_predict"] == 50
    assert captured["json"]["stream"] is False
