"""API HTTP compatibile con il pattern OpenAI-like, servita in locale.

E' la stessa interfaccia che, in produzione, verrebbe servita da un
cluster scalabile (vedi docs/ARCHITECTURE.md) — qui gira su un singolo
processo sul PC dell'utente. Serve anche l'interfaccia web di chat
(`local_ai/web/index.html`) sulla radice `/`.

Uso:
    uvicorn local_ai.api:app --reload
    # poi apri http://localhost:8000 nel browser
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from local_ai.engine import InferenceEngine, get_engine

WEB_DIR = Path(__file__).resolve().parent / "web"

app = FastAPI(title="Planet-Earth Local AI", version="0.2.0")


@lru_cache(maxsize=1)
def _engine() -> InferenceEngine:
    return get_engine()


class Message(BaseModel):
    role: str
    content: str


class GenerateRequest(BaseModel):
    prompt: str
    max_new_tokens: int = 200
    history: list[Message] = []


class GenerateResponse(BaseModel):
    text: str


def build_prompt(prompt: str, history: list[Message]) -> str:
    """Compone la cronologia in un unico prompt testuale.

    L'interfaccia `InferenceEngine` accetta una singola stringa, quindi la
    conversazione viene resa come trascritto. I modelli instruct serviti da
    Ollama seguono bene questo formato; il MicroGPT didattico ha un
    `block_size` molto piccolo e in pratica vede solo la parte finale.
    """

    if not history:
        return prompt

    lines = [
        f"{'Utente' if message.role == 'user' else 'AI'}: {message.content}"
        for message in history
    ]
    lines.append(f"Utente: {prompt}")
    lines.append("AI:")
    return "\n".join(lines)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/v1/engine")
def engine_info() -> dict:
    """Descrive il motore attivo, mostrato nell'intestazione della chat."""

    engine = _engine()
    # Solo i motori che espongono un nome di modello testuale (es. Ollama)
    # lo riportano: su LocalMicroGPTEngine `model` e' il modulo PyTorch.
    model = getattr(engine, "model", None)
    return {
        "engine": type(engine).__name__,
        "model": model if isinstance(model, str) else None,
    }


@app.post("/v1/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    prompt = build_prompt(request.prompt, request.history)
    text = _engine().generate(prompt, max_new_tokens=request.max_new_tokens)
    return GenerateResponse(text=text)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")
