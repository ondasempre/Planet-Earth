import pytest
from fastapi.testclient import TestClient

from local_ai import api
from local_ai.api import Message, app, build_prompt


class FakeEngine:
    """Motore finto: registra il prompt ricevuto, per ispezionarlo."""

    model = "fake-model"

    def __init__(self):
        self.last_prompt = None

    def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
        self.last_prompt = prompt
        return "risposta"


@pytest.fixture
def engine(monkeypatch):
    """Sostituisce il motore reale con FakeEngine per la durata del test."""

    fake = FakeEngine()
    monkeypatch.setattr(api, "_engine", lambda: fake)
    return fake


@pytest.fixture
def client(engine):
    return TestClient(app)


def test_build_prompt_without_history_is_the_prompt_itself():
    assert build_prompt("Ciao", []) == "Ciao"


def test_build_prompt_renders_conversation_transcript():
    history = [
        Message(role="user", content="Come ti chiami?"),
        Message(role="ai", content="Sono Planet-Earth."),
    ]
    prompt = build_prompt("E cosa sai fare?", history)

    assert prompt == (
        "Utente: Come ti chiami?\n"
        "AI: Sono Planet-Earth.\n"
        "Utente: E cosa sai fare?\n"
        "AI:"
    )


def test_health_endpoint(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_engine_info_reports_active_engine(client):
    body = client.get("/v1/engine").json()

    assert body == {"engine": "FakeEngine", "model": "fake-model"}


def test_engine_info_ignores_non_textual_model_attribute(monkeypatch):
    """Su LocalMicroGPTEngine `model` e' il modulo PyTorch, non serializzabile."""

    class EngineWithObjectModel:
        model = object()

        def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
            return "risposta"

    monkeypatch.setattr(api, "_engine", lambda: EngineWithObjectModel())
    body = TestClient(app).get("/v1/engine").json()

    assert body == {"engine": "EngineWithObjectModel", "model": None}


def test_generate_passes_history_to_engine(client, engine):
    response = client.post(
        "/v1/generate",
        json={
            "prompt": "E poi?",
            "history": [{"role": "user", "content": "Ciao"}, {"role": "ai", "content": "Ciao!"}],
            "max_new_tokens": 42,
        },
    )

    assert response.status_code == 200
    assert response.json() == {"text": "risposta"}
    assert engine.last_prompt == "Utente: Ciao\nAI: Ciao!\nUtente: E poi?\nAI:"


def test_index_serves_the_chat_page(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "Planet-Earth" in response.text
    assert "/v1/generate" in response.text
