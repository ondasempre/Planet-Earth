# Muse Glimmer in locale

[Muse Glimmer](https://research.meta.ai/blog/introducing-muse-glimmer-open-agentic-model)
è il modello open-weight da 30B di Meta Superintelligence Labs pensato per
carichi **agentici che girano sul dispositivo**: multimodale (immagini +
testo), contesto oltre i 128K token, function calling nativo, licenza
Apache 2.0. È il modello di riferimento di Planet-Earth quando serve
un'AI privata davvero capace, non la demo didattica MicroGPT.

Nessun prompt lascia la tua macchina: i pesi stanno sul tuo disco e
l'inferenza gira sulla tua CPU/GPU.

## Installazione rapida

```bash
./scripts/install_muse_glimmer.sh
```

Lo script verifica i prerequisiti, sceglie il build giusto per la tua
piattaforma, scarica i pesi e prova una generazione per confermare che
tutto funzioni. Poi:

```bash
export AI_ENGINE=muse-glimmer
python -m local_ai.cli                # chat da terminale
uvicorn local_ai.api:app --reload     # API HTTP locale
```

## Verificare l'installazione

```bash
./scripts/check_muse_glimmer.sh
```

Su Windows, senza WSL o Git Bash, usa la versione PowerShell:

```powershell
.\scripts\check_muse_glimmer.ps1
```

Entrambi controllano gli stessi percorsi (tag in Ollama, pesi nella cache
di Hugging Face o GGUF in `models/`), provano una generazione reale e
stampano un verdetto con i comandi da usare. Non scaricano nulla; con
`--no-generate` (`-NoGenerate` in PowerShell) saltano anche l'inferenza.

> Nota per Windows PowerShell 5.1: `&&` non e' un separatore valido, usa
> `;` per concatenare i comandi. E gli script `.sh` richiedono bash
> (WSL o Git Bash), non girano in PowerShell.

## Quale build scegliere

| Macchina | Comando | Note |
| --- | --- | --- |
| Mac Apple Silicon (M1–M4) | `ollama pull muse-glimmer:30b-mlx` | Motore MLX di Ollama, il più veloce su Mac. Scelto in automatico dallo script. |
| Windows/Linux + GPU NVIDIA | `ollama pull muse-glimmer:30b` | Con ~20 GB di VRAM il modello sta interamente in GPU (≈19 GB con contesto 128K). |
| Windows/Linux + GPU AMD (Radeon, Ryzen AI Max) | `ollama pull muse-glimmer:30b` | Ollama usa il backend ROCm/Vulkan. In alternativa GGUF + llama.cpp. |
| Solo CPU / GPU integrata | `./scripts/install_muse_glimmer.sh --source hf --quant Q4_K_M` | Funziona, ma lentamente: valuta un modello più piccolo per l'uso interattivo. |

Memoria consigliata (target ufficiali di Meta):

| Memoria | Cosa ci sta | Contesto realistico |
| --- | --- | --- |
| 24 GB | K-Quant-17GB / `Q4_K_M` (~16,8 GB di pesi) | 8–16K token |
| 32 GB | K-Quant dinamica | 16–32K token |
| 64 GB+ | pesi BF16 completi | 128K token |

Sotto i 24 GB il modello gira comunque, ma con offload su disco e quindi
molto più lentamente. Lo script avvisa e chiede conferma prima di
scaricare diversi GB su una macchina sotto soglia.

## Percorso alternativo: pesi ufficiali da Hugging Face

Se preferisci i pesi ufficiali serviti da llama.cpp invece che da Ollama:

```bash
./scripts/install_muse_glimmer.sh --source hf --quant Q4_K_M
llama-server -m models/muse-glimmer/<file>.gguf -c 8192 --port 8080

export AI_ENGINE=remote
export AI_REMOTE_ENDPOINT=http://localhost:8080
```

`llama-server` espone una API compatibile OpenAI, quindi Planet-Earth ci
parla con `RemoteScalableEngine`: nonostante il nome, il server gira sul
tuo PC. È lo stesso codice che in produzione punterebbe a un cluster
vLLM — vedi [`ARCHITECTURE.md`](ARCHITECTURE.md).

Repository ufficiali ([`meta-models`](https://huggingface.co/meta-models)):

| Repo | Contenuto |
| --- | --- |
| `meta-models/Muse-Glimmer-30B` | pesi BF16 completi |
| `meta-models/Muse-Glimmer-30B-GGUF` | quantizzazioni per llama.cpp |
| `meta-models/Muse-Glimmer-30B-ExecuTorch-PTE` | build ExecuTorch per mobile/edge |
| `meta-models/Muse-Glimmer-30B-assistant` | variante assistant |

## Configurazione

| Variabile | Default | Significato |
| --- | --- | --- |
| `AI_ENGINE` | `local` | `muse-glimmer` per attivare questo motore |
| `MUSE_GLIMMER_MODEL` | `muse-glimmer:30b` (`:30b-mlx` su Apple Silicon) | tag Ollama da usare |
| `MUSE_GLIMMER_NUM_CTX` | `8192` | finestra di contesto; alzala se hai memoria |
| `MUSE_GLIMMER_TIMEOUT` | `300` | timeout in secondi della richiesta |
| `OLLAMA_HOST` | `http://localhost:11434` | endpoint di Ollama |

`MuseGlimmerEngine` (`local_ai/engine.py`) è una specializzazione di
`OllamaEngine`: cambia solo i default (tag del modello, contesto più
ampio, timeout più generoso, perché un 30B risponde più lentamente di un
3B). Dietro resta la stessa interfaccia `InferenceEngine`, quindi CLI e
API non cambiano di una riga.

## Con Docker Compose

```bash
OLLAMA_MODEL=muse-glimmer:30b docker compose up
docker compose exec ollama ollama pull muse-glimmer:30b   # una tantum
```

Assegna al container di Ollama abbastanza memoria (≥24 GB) o il modello
verrà scaricato su disco durante l'inferenza.

## Risoluzione dei problemi

- **`model not found`** — il tag non è ancora stato scaricato:
  `ollama pull muse-glimmer:30b`. Su Apple Silicon serve il tag `-mlx`.
- **Risposte lentissime / la macchina va in swap** — memoria insufficiente
  per il contesto scelto: abbassa `MUSE_GLIMMER_NUM_CTX` (es. `4096`) o
  usa una quantizzazione più piccola.
- **Timeout della richiesta** — alza `MUSE_GLIMMER_TIMEOUT`; la prima
  generazione dopo il download include il caricamento dei pesi in memoria.
- **Ollama non risponde** — su Linux `ollama serve` (o
  `systemctl start ollama`), su macOS apri l'app Ollama.
