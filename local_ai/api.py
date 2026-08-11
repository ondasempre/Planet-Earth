"""API HTTP compatibile con il pattern OpenAI-like, servita in locale.

E' la stessa interfaccia che, in produzione, verrebbe servita da un
cluster scalabile (vedi docs/ARCHITECTURE.md) — qui gira su un singolo
processo sul PC dell'utente.

Uso:
    uvicorn local_ai.api:app --reload
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import FastAPI
from pydantic import BaseModel

from local_ai.engine import InferenceEngine, get_engine

app = FastAPI(title="Planet-Earth Local AI", version="0.1.0")


@lru_cache(maxsize=1)
def _engine() -> InferenceEngine:
    return get_engine()


class GenerateRequest(BaseModel):
    prompt: str
    max_new_tokens: int = 200


class GenerateResponse(BaseModel):
    text: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "engine": _engine().describe()}


@app.post("/v1/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    text = _engine().generate(request.prompt, max_new_tokens=request.max_new_tokens)
    return GenerateResponse(text=text)
