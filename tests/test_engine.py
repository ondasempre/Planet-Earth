from pathlib import Path

from local_ai.engine import LocalMicroGPTEngine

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
