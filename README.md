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
  altre applicazioni, che serve anche l'interfaccia web di chat.
- **`local_ai/web/index.html`** — chat nel browser, file statico singolo
  senza dipendenze esterne (funziona offline).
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

# In alternativa, avvia l'interfaccia web di chat
uvicorn local_ai.api:app --reload
# poi apri http://localhost:8000 nel browser
```

### Interfaccia web di chat

Avviando l'API (`uvicorn local_ai.api:app --reload`) e aprendo
<http://localhost:8000> trovi una chat nel browser: cronologia della
conversazione, tema chiaro/scuro automatico, indicazione del motore
attivo. La pagina è un unico file statico senza dipendenze esterne
(nessuna CDN), quindi funziona anche completamente offline.

La stessa API resta utilizzabile da riga di comando:

```bash
curl -X POST localhost:8000/v1/generate -H "Content-Type: application/json" \
  -d '{"prompt": "Planet-Earth", "max_new_tokens": 100}'

curl localhost:8000/v1/engine   # quale motore è attivo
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

## Architettura in breve

```
Locale, didattico   Client → CLI/API locale → LocalMicroGPTEngine → modello sul disco
Locale, capace      Client → CLI/API locale → OllamaEngine → Ollama (Llama/Mistral/Qwen) sul disco
Cloud (scala)       Client → API gateway → RemoteScalableEngine → cluster K8s (vLLM/TGI) con GPU
```

Stessa interfaccia applicativa (`InferenceEngine.generate(prompt)`), motore
intercambiabile via configurazione (`AI_ENGINE=local` / `AI_ENGINE=remote`).
Dettagli completi, incluso un esempio di deployment Kubernetes con
autoscaling, in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Documentazione

- **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** — come si passa dal
  motore locale a un servizio cloud scalabile e multi-tenant: containerizzazione,
  Kubernetes, model serving (vLLM/TGI/Triton), autoscaling, osservabilità.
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
│   ├── api.py                  # API HTTP locale + serve la chat web
│   └── web/index.html            # interfaccia web di chat
├── data/corpus.txt      # corpus di addestramento della demo
├── checkpoints/            # modello addestrato (generato da train.py)
├── docs/
│   ├── ARCHITECTURE.md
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
- [x] Interfaccia web di chat
- [ ] RAG (Retrieval-Augmented Generation) su documenti personali
- [ ] Deployment cloud multi-tenant di riferimento (Kubernetes + vLLM)

## Licenza

Da definire.
