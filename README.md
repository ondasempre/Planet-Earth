# Planet-Earth

AI eseguibile **in locale sul proprio PC** — privata, gratuita, offline — con
un'architettura pensata fin dall'inizio per scalare verso un servizio cloud
professionale quando serve. Questo repository contiene una demo funzionante
del motore di inferenza locale, più la documentazione tecnica e di business
per portare l'idea a un vero prodotto.

## Indice

- [Cosa contiene questo repository](#cosa-contiene-questo-repository)
- [Quickstart](#quickstart)
- [Architettura in breve](#architettura-in-breve)
- [Documentazione](#documentazione)
- [Requisiti](#requisiti)
- [Struttura del progetto](#struttura-del-progetto)
- [Roadmap](#roadmap)
- [Licenza](#licenza)

## Cosa contiene questo repository

Una demo end-to-end di AI locale, scritta in Python/PyTorch, senza
dipendenze da servizi esterni:

- **`local_ai/model.py`** — un piccolo Transformer decoder-only a livello di
  carattere ("MicroGPT"), addestrabile in pochi minuti su CPU.
- **`local_ai/train.py`** — addestra il modello sul corpus locale
  (`data/corpus.txt`) e salva un checkpoint.
- **`local_ai/engine.py`** — l'astrazione chiave del progetto: una singola
  interfaccia `InferenceEngine`, soddisfatta oggi da un motore locale e
  domani da un endpoint cloud scalabile, senza cambiare il resto del codice.
- **`local_ai/cli.py`** — chat da terminale con il motore locale.
- **`local_ai/api.py`** — API HTTP (FastAPI) per integrare l'AI locale in
  altre applicazioni.
- **`Dockerfile`** — containerizza il motore, primo passo verso il deploy su
  server o cluster.

> Il modello incluso di default è intenzionalmente piccolo e didattico: si
> addestra in pochi minuti su CPU e non richiede di scaricare pesi
> pre-addestrati da internet, così la demo funziona ovunque, anche offline.
> La stessa architettura (`InferenceEngine`) ospita già, in alternativa,
> modelli locali più capaci tramite Ollama (`OllamaEngine`, vedi sotto) o un
> vero endpoint cloud in produzione (`RemoteScalableEngine`) — vedi
> `docs/ARCHITECTURE.md`.

## Quickstart

```bash
# 1. Clona il repository
git clone https://github.com/ondasempre/planet-earth.git
cd planet-earth

# 2. Crea un ambiente virtuale e installa le dipendenze
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Addestra il modello locale (circa 1-2 minuti su CPU)
python -m local_ai.train

# 4. Chatta con l'AI, interamente in locale
python -m local_ai.cli

# In alternativa, avvia l'API HTTP locale
uvicorn local_ai.api:app --reload
# poi: curl -X POST localhost:8000/v1/generate -H "Content-Type: application/json" \
#        -d '{"prompt": "Planet-Earth", "max_new_tokens": 100}'
```

Con Docker:

```bash
docker build -t planet-earth-ai .
docker run -p 8000:8000 planet-earth-ai
```

### Modalità Ollama (modello locale più capace)

Il MicroGPT incluso è una demo didattica. Per un'AI privata più capace,
sempre interamente sul tuo PC, puoi collegare un modello servito da
[Ollama](https://ollama.com) (Llama, Mistral, Qwen, ecc.):

```bash
# 1. Installa Ollama (https://ollama.com/download) e scarica un modello
ollama pull llama3.2

# 2. Punta Planet-Earth a Ollama invece che al MicroGPT
export AI_ENGINE=ollama
export OLLAMA_MODEL=llama3.2        # opzionale, default: llama3.2
export OLLAMA_HOST=http://localhost:11434  # opzionale, default mostrato

# 3. Chatta o avvia l'API come prima: userà Ollama sotto il cofano
python -m local_ai.cli
uvicorn local_ai.api:app --reload
```

Oppure, con Docker Compose, per avviare in un colpo solo sia Ollama sia
l'API di Planet-Earth già collegata ad esso:

```bash
docker compose up
docker compose exec ollama ollama pull llama3.2   # una tantum, scarica il modello
```

Anche in questa modalità nessun prompt lascia la tua macchina: Ollama gira
in locale (o nel container accanto), non è un servizio cloud.

### Modalità Muse Glimmer (modello agentico da 30B, sul tuo PC)

[Muse Glimmer](https://research.meta.ai/blog/introducing-muse-glimmer-open-agentic-model)
è il modello open-weight da 30B di Meta pensato per carichi agentici che
girano sul dispositivo: multimodale, contesto oltre 128K token, function
calling nativo, licenza Apache 2.0. Uno script fa tutta l'installazione:

```bash
./scripts/install_muse_glimmer.sh     # verifica prerequisiti, sceglie il build, scarica e prova

export AI_ENGINE=muse-glimmer
python -m local_ai.cli                # oppure: uvicorn local_ai.api:app --reload
```

Lo script sceglie da sé il build giusto (`muse-glimmer:30b-mlx` su Apple
Silicon, `muse-glimmer:30b` altrove) e avvisa se la macchina ha meno dei
24 GB di memoria consigliati. In alternativa può scaricare i pesi GGUF
ufficiali da Hugging Face (`meta-models/Muse-Glimmer-30B-GGUF`) da servire
con llama.cpp:

```bash
./scripts/install_muse_glimmer.sh --source hf --quant Q4_K_M
```

Per sapere se il modello e' gia' installato su una macchina:

```bash
./scripts/check_muse_glimmer.sh     # presenza, prova di generazione, verdetto
```

```powershell
.\scripts\check_muse_glimmer.ps1   # stessa verifica, su Windows senza WSL
```

Guida completa — build per piattaforma, requisiti di memoria, variabili di
configurazione, troubleshooting — in
[`docs/MUSE_GLIMMER.md`](docs/MUSE_GLIMMER.md).

## Architettura in breve

```
Locale, didattico   Client → CLI/API locale → LocalMicroGPTEngine → modello sul disco
Locale, capace      Client → CLI/API locale → OllamaEngine → Ollama (Llama/Mistral/Qwen) sul disco
Locale, agentico    Client → CLI/API locale → MuseGlimmerEngine → Muse Glimmer 30B sul disco
Cloud (scala)       Client → API gateway → RemoteScalableEngine → cluster K8s (vLLM/TGI) con GPU
```

Stessa interfaccia applicativa (`InferenceEngine.generate(prompt)`), motore
intercambiabile via configurazione (`AI_ENGINE=local` / `AI_ENGINE=ollama` /
`AI_ENGINE=muse-glimmer` / `AI_ENGINE=remote`).
Dettagli completi, incluso un esempio di deployment Kubernetes con
autoscaling, in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Documentazione

- **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** — come si passa dal
  motore locale a un servizio cloud scalabile e multi-tenant: containerizzazione,
  Kubernetes, model serving (vLLM/TGI/Triton), autoscaling, osservabilità.
- **[`docs/MUSE_GLIMMER.md`](docs/MUSE_GLIMMER.md)** — installare ed
  eseguire Muse Glimmer 30B sul proprio PC: build per piattaforma,
  requisiti di memoria, pesi ufficiali da Hugging Face, troubleshooting.
- **[`docs/BUSINESS_PROPOSAL.md`](docs/BUSINESS_PROPOSAL.md)** — proposta di
  business pensata per una startup: problema, soluzione, segmenti di mercato,
  modello di pricing a livelli, differenziazione competitiva, roadmap.

## Requisiti

- Python 3.10+
- ~500 MB di spazio libero (dipendenze, principalmente PyTorch)
- Nessuna GPU necessaria per la demo locale (funziona su CPU)

## Struttura del progetto

```
planet-earth/
├── local_ai/
│   ├── model.py       # architettura del modello (MicroGPT)
│   ├── tokenizer.py    # tokenizer a livello di carattere
│   ├── train.py          # script di addestramento locale
│   ├── engine.py           # astrazione locale/Ollama/cloud
│   ├── cli.py                # chat da terminale
│   └── api.py                  # API HTTP locale
├── scripts/
│   ├── install_muse_glimmer.sh   # installa Muse Glimmer 30B in locale
│   ├── check_muse_glimmer.sh     # verifica se e' installato e funzionante
│   └── check_muse_glimmer.ps1    # come sopra, per Windows PowerShell
├── data/corpus.txt      # corpus di addestramento della demo
├── checkpoints/            # modello addestrato (generato da train.py)
├── docs/
│   ├── ARCHITECTURE.md
│   ├── MUSE_GLIMMER.md
│   └── BUSINESS_PROPOSAL.md
├── tests/
├── Dockerfile
├── docker-compose.yml    # app + Ollama, collegati automaticamente
└── requirements.txt
```

## Roadmap

- [x] Motore di AI addestrabile ed eseguibile interamente in locale
- [x] CLI e API HTTP locali
- [x] Containerizzazione (Dockerfile)
- [x] Integrazione con modelli locali più capaci (Llama/Mistral/Qwen via Ollama)
- [x] Supporto a Muse Glimmer 30B (modello agentico multimodale, on-device)
- [ ] Interfaccia web di chat
- [ ] RAG (Retrieval-Augmented Generation) su documenti personali
- [ ] Deployment cloud multi-tenant di riferimento (Kubernetes + vLLM)

## Licenza

Da definire.
