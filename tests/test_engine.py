from pathlib import Path

import httpx

from local_ai.engine import (
    LocalMicroGPTEngine,
    MuseGlimmerEngine,
    OllamaEngine,
    default_muse_glimmer_model,
    get_engine,
)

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


def _capture_ollama_call(monkeypatch, captured):
    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        captured["timeout"] = timeout
        return httpx.Response(200, json={"response": "ok"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)


def test_muse_glimmer_engine_uses_platform_default_tag(monkeypatch):
    monkeypatch.delenv("MUSE_GLIMMER_MODEL", raising=False)
    monkeypatch.delenv("MUSE_GLIMMER_NUM_CTX", raising=False)
    monkeypatch.delenv("MUSE_GLIMMER_TIMEOUT", raising=False)
    captured = {}
    _capture_ollama_call(monkeypatch, captured)

    engine = MuseGlimmerEngine(host="http://localhost:11434")
    assert engine.model == default_muse_glimmer_model()
    assert engine.model.startswith("muse-glimmer:30b")

    assert engine.generate("Ciao", max_new_tokens=64) == "ok"
    assert captured["url"] == "http://localhost:11434/api/generate"
    assert captured["json"]["model"] == engine.model
    assert captured["json"]["options"]["num_predict"] == 64
    # Contesto ampio e timeout generoso: un 30B risponde piu' lentamente.
    assert captured["json"]["options"]["num_ctx"] == 8192
    assert captured["timeout"] == 300.0


def test_muse_glimmer_engine_honours_env_overrides(monkeypatch):
    monkeypatch.setenv("MUSE_GLIMMER_MODEL", "muse-glimmer:30b-mlx")
    monkeypatch.setenv("MUSE_GLIMMER_NUM_CTX", "32768")
    monkeypatch.setenv("MUSE_GLIMMER_TIMEOUT", "600")
    captured = {}
    _capture_ollama_call(monkeypatch, captured)

    engine = MuseGlimmerEngine()
    engine.generate("Ciao")

    assert captured["json"]["model"] == "muse-glimmer:30b-mlx"
    assert captured["json"]["options"]["num_ctx"] == 32768
    assert captured["timeout"] == 600.0


def test_get_engine_selects_muse_glimmer(monkeypatch):
    monkeypatch.setenv("AI_ENGINE", "muse-glimmer")
    monkeypatch.delenv("MUSE_GLIMMER_MODEL", raising=False)

    engine = get_engine()

    assert isinstance(engine, MuseGlimmerEngine)
    assert engine.model == default_muse_glimmer_model()
