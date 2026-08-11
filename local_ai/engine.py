"""Astrazione del motore di inferenza.

Il resto dell'applicazione (CLI, API) parla solo con `InferenceEngine`.
Questo e' il punto chiave dell'architettura: la stessa interfaccia puo'
essere soddisfatta da modelli diversi, senza toccare il codice che la usa:

- `LocalMicroGPTEngine` — il modello giocattolo addestrato in locale in
  questo repository. Zero dipendenze esterne, funziona ovunque, anche
  offline: utile come fallback e come esempio didattico della pipeline.
- `OllamaEngine` — un vero modello linguistico (Llama, Mistral, Qwen, Phi,
  ...) servito da Ollama in esecuzione sul PC dell'utente. E' il motore
  locale "di prodotto": stessa privacy e stesso funzionamento offline del
  MicroGPT, ma con qualita' da LLM reale.
- `RemoteScalableEngine` — un endpoint HTTP scalabile in cloud (dietro
  vLLM/TGI/Triton su Kubernetes), per la produzione su larga scala.

Vedi docs/ARCHITECTURE.md per il percorso di scala completo.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

import torch

from local_ai.model import MicroGPT, MicroGPTConfig
from local_ai.tokenizer import CharTokenizer

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.2"


class InferenceEngine(Protocol):
    def generate(self, prompt: str, max_new_tokens: int = 200) -> str: ...

    def describe(self) -> str: ...


class LocalMicroGPTEngine:
    """Il modello didattico: nessuna dipendenza esterna, nessuna rete."""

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

    def describe(self) -> str:
        return "microgpt (modello didattico locale, senza dipendenze esterne)"


class OllamaEngine:
    """Un vero LLM locale, servito da Ollama (https://ollama.com).

    Richiede che Ollama sia installato e in esecuzione sul PC dell'utente
    (`ollama serve`, spesso avviato in automatico dall'app) e che il
    modello scelto sia stato scaricato (`ollama pull <modello>`). Tutta
    l'inferenza avviene comunque in locale: nessun dato lascia il PC.
    """

    def __init__(
        self,
        host: str = DEFAULT_OLLAMA_HOST,
        model: str = DEFAULT_OLLAMA_MODEL,
        timeout: float = 120.0,
    ):
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
        import httpx

        try:
            response = httpx.post(
                f"{self.host}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": max_new_tokens},
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
        except httpx.ConnectError as exc:
            raise RuntimeError(
                f"Impossibile raggiungere Ollama su {self.host}. Avvialo con "
                f"`ollama serve` e assicurati di aver scaricato il modello con "
                f"`ollama pull {self.model}`."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Ollama ha risposto con un errore per il modello '{self.model}'. "
                f"Verifica di averlo scaricato con `ollama pull {self.model}`."
            ) from exc

        return response.json()["response"]

    def describe(self) -> str:
        return f"ollama:{self.model} ({self.host})"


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

    def describe(self) -> str:
        return f"remote ({self.endpoint})"


def _ollama_reachable(host: str, timeout: float = 0.5) -> bool:
    import httpx

    try:
        httpx.get(f"{host.rstrip('/')}/api/tags", timeout=timeout)
        return True
    except httpx.HTTPError:
        return False


def get_engine() -> InferenceEngine:
    """Seleziona il motore in base alla configurazione (env var AI_ENGINE).

    AI_ENGINE=auto (default) -> usa Ollama se raggiungibile, altrimenti
                                 ripiega su microgpt.
    AI_ENGINE=ollama         -> forza OllamaEngine (OLLAMA_HOST, OLLAMA_MODEL).
    AI_ENGINE=microgpt       -> forza LocalMicroGPTEngine.
    AI_ENGINE=remote         -> forza RemoteScalableEngine (AI_REMOTE_ENDPOINT).
    """

    engine_kind = os.getenv("AI_ENGINE", "auto")
    ollama_host = os.getenv("OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    ollama_model = os.getenv("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)

    if engine_kind == "auto":
        engine_kind = "ollama" if _ollama_reachable(ollama_host) else "microgpt"

    if engine_kind == "ollama":
        return OllamaEngine(host=ollama_host, model=ollama_model)

    if engine_kind == "microgpt":
        return LocalMicroGPTEngine()

    if engine_kind == "remote":
        endpoint = os.getenv("AI_REMOTE_ENDPOINT")
        if not endpoint:
            raise RuntimeError("AI_REMOTE_ENDPOINT non impostato per AI_ENGINE=remote")
        return RemoteScalableEngine(endpoint=endpoint, api_key=os.getenv("AI_REMOTE_API_KEY"))

    raise ValueError(f"AI_ENGINE sconosciuto: {engine_kind!r}")
