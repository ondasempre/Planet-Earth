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
import platform
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parent.parent


class InferenceEngine(Protocol):
    def generate(self, prompt: str, max_new_tokens: int = 200) -> str: ...


class LocalMicroGPTEngine:
    """Esegue interamente sul PC dell'utente: nessuna chiamata di rete.

    torch e il modello sono importati qui, non a livello di modulo, cosi'
    chi usa solo `OllamaEngine` non deve installare PyTorch.
    """

    def __init__(
        self,
        checkpoint: Path = ROOT / "checkpoints" / "microgpt.pt",
        vocab: Path = ROOT / "checkpoints" / "vocab.json",
    ):
        import torch

        from local_ai.model import MicroGPT, MicroGPTConfig
        from local_ai.tokenizer import CharTokenizer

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
        import torch

        ids = self.tokenizer.encode(prompt) or self.tokenizer.encode(" ")
        idx = torch.tensor([ids], dtype=torch.long, device=self.device)
        out = self.model.generate(idx, max_new_tokens=max_new_tokens)
        return self.tokenizer.decode(out[0].tolist())


class OllamaEngine:
    """Modello locale piu' capace (Llama/Mistral/Qwen/...) servito da Ollama.

    Ollama (https://ollama.com) scarica ed esegue i pesi del modello
    interamente sul PC dell'utente e li espone su una API HTTP locale
    (di default `http://localhost:11434`). Nessun prompt lascia la
    macchina: e' la via per avere un'AI privata piu' capace del MicroGPT
    didattico, restando dietro la stessa interfaccia `InferenceEngine`.

    Richiede che Ollama sia installato e in esecuzione, e che il modello
    scelto sia gia' stato scaricato, es.:
        ollama pull llama3.2
    """

    def __init__(
        self,
        model: str | None = None,
        host: str | None = None,
        timeout: float = 120.0,
        options: dict | None = None,
    ):
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self.timeout = timeout
        self.options = dict(options or {})

    def generate(self, prompt: str, max_new_tokens: int = 200) -> str:
        import httpx

        response = httpx.post(
            f"{self.host}/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": max_new_tokens, **self.options},
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["response"]


MUSE_GLIMMER_DEFAULT_MODEL = "muse-glimmer:30b"
MUSE_GLIMMER_APPLE_SILICON_MODEL = "muse-glimmer:30b-mlx"


def default_muse_glimmer_model() -> str:
    """Tag Ollama consigliato per questa macchina.

    Su Apple Silicon Ollama serve Muse Glimmer con il motore MLX
    (`muse-glimmer:30b-mlx`), altrove con il build standard.
    """

    if platform.system() == "Darwin" and platform.machine() in {"arm64", "aarch64"}:
        return MUSE_GLIMMER_APPLE_SILICON_MODEL
    return MUSE_GLIMMER_DEFAULT_MODEL


class MuseGlimmerEngine(OllamaEngine):
    """Muse Glimmer (Meta, 30B, Apache 2.0) eseguito in locale via Ollama.

    Muse Glimmer e' un modello open-weight multimodale pensato per carichi
    agentici che girano sul dispositivo: contesto oltre i 128K token e
    function calling nativo. Gira dietro la stessa interfaccia
    `InferenceEngine` di tutti gli altri motori, quindi CLI e API non
    cambiano di una riga.

    Rispetto a `OllamaEngine` cambia solo la configurazione di default:
    il tag del modello (scelto in base alla piattaforma), una finestra di
    contesto piu' ampia e un timeout piu' generoso, perche' un 30B su CPU
    o su GPU consumer risponde piu' lentamente di un modello da 3B.

    Installazione (una tantum):
        ./scripts/install_muse_glimmer.sh
    oppure, a mano:
        ollama pull muse-glimmer:30b        # muse-glimmer:30b-mlx su Apple Silicon
    """

    def __init__(
        self,
        model: str | None = None,
        host: str | None = None,
        timeout: float | None = None,
        num_ctx: int | None = None,
    ):
        super().__init__(
            model=model or os.getenv("MUSE_GLIMMER_MODEL") or default_muse_glimmer_model(),
            host=host,
            timeout=timeout if timeout is not None else float(os.getenv("MUSE_GLIMMER_TIMEOUT", "300")),
            options={"num_ctx": num_ctx or int(os.getenv("MUSE_GLIMMER_NUM_CTX", "8192"))},
        )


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
    AI_ENGINE=ollama          -> OllamaEngine, modello locale piu' capace via Ollama.
    AI_ENGINE=muse-glimmer    -> MuseGlimmerEngine, Muse Glimmer 30B in locale via Ollama.
    AI_ENGINE=remote          -> RemoteScalableEngine, richiede AI_REMOTE_ENDPOINT.
    """

    engine_kind = os.getenv("AI_ENGINE", "local")

    if engine_kind == "local":
        return LocalMicroGPTEngine()

    if engine_kind == "ollama":
        return OllamaEngine(model=os.getenv("OLLAMA_MODEL"), host=os.getenv("OLLAMA_HOST"))

    if engine_kind in {"muse-glimmer", "muse_glimmer", "muse"}:
        return MuseGlimmerEngine(model=os.getenv("MUSE_GLIMMER_MODEL"), host=os.getenv("OLLAMA_HOST"))

    if engine_kind == "remote":
        endpoint = os.getenv("AI_REMOTE_ENDPOINT")
        if not endpoint:
            raise RuntimeError("AI_REMOTE_ENDPOINT non impostato per AI_ENGINE=remote")
        return RemoteScalableEngine(endpoint=endpoint, api_key=os.getenv("AI_REMOTE_API_KEY"))

    raise ValueError(f"AI_ENGINE sconosciuto: {engine_kind!r}")
