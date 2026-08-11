"""Astrazione del motore di inferenza.

Il resto dell'applicazione (CLI, API) parla solo con `InferenceEngine`.
Questo e' il punto chiave dell'architettura: la stessa interfaccia puo'
essere soddisfatta da un modello minuscolo addestrato in locale (per lo
sviluppo, la privacy e l'uso offline) oppure da un servizio remoto
scalabile in cloud (per la produzione), senza toccare il codice che la
usa. Vedi docs/ARCHITECTURE.md per il percorso di scala completo.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

import torch

from local_ai.model import MicroGPT, MicroGPTConfig
from local_ai.tokenizer import CharTokenizer

ROOT = Path(__file__).resolve().parent.parent


class InferenceEngine(Protocol):
    def generate(self, prompt: str, max_new_tokens: int = 200) -> str: ...


class LocalMicroGPTEngine:
    """Esegue interamente sul PC dell'utente: nessuna chiamata di rete."""

    def __init__(
        self,
        checkpoint: Path = ROOT / "checkpoints" / "microgpt.pt",
        vocab: Path = ROOT / "checkpoints" / "vocab.json",
    ):
        if not checkpoint.exists() or not vocab.exists():
            raise FileNotFoundError(
                "Checkpoint non trovato. Esegui prima: python -m local_ai.train"
            )
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = CharTokenizer.load(vocab)

        ckpt = torch.load(checkpoint, map_location=self.device)
        config = MicroGPTConfig(**ckpt["config"])
        self.model = MicroGPT(config).to(self.device)
        self.model.load_state_dict(ckpt["model_state"])
        self.model.eval()

    def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
        ids = self.tokenizer.encode(prompt) or self.tokenizer.encode(" ")
        idx = torch.tensor([ids], dtype=torch.long, device=self.device)
        out = self.model.generate(idx, max_new_tokens=max_new_tokens)
        return self.tokenizer.decode(out[0].tolist())


class RemoteScalableEngine:
    """Rappresenta un motore di produzione, dietro un endpoint HTTP scalabile.

    In produzione questo endpoint tipicamente e' un servizio di model
    serving (es. vLLM, Text Generation Inference, NVIDIA Triton) esposto
    da un cluster Kubernetes con autoscaling — vedi docs/ARCHITECTURE.md.
    Qui e' implementato come client HTTP minimale verso una API compatibile
    con lo standard "OpenAI-like" (`POST /v1/completions`).
    """

    def __init__(self, endpoint: str, api_key: str | None = None, timeout: float = 30.0):
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
        import httpx

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        response = httpx.post(
            f"{self.endpoint}/v1/completions",
            json={"prompt": prompt, "max_tokens": max_new_tokens},
            headers=headers,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["text"]


def get_engine() -> InferenceEngine:
    """Seleziona il motore in base alla configurazione (env var AI_ENGINE).

    AI_ENGINE=local (default) -> LocalMicroGPTEngine, gira sul PC.
    AI_ENGINE=remote          -> RemoteScalableEngine, richiede AI_REMOTE_ENDPOINT.
    """

    engine_kind = os.getenv("AI_ENGINE", "local")

    if engine_kind == "local":
        return LocalMicroGPTEngine()

    if engine_kind == "remote":
        endpoint = os.getenv("AI_REMOTE_ENDPOINT")
        if not endpoint:
            raise RuntimeError("AI_REMOTE_ENDPOINT non impostato per AI_ENGINE=remote")
        return RemoteScalableEngine(endpoint=endpoint, api_key=os.getenv("AI_REMOTE_API_KEY"))

    raise ValueError(f"AI_ENGINE sconosciuto: {engine_kind!r}")
