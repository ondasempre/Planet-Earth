# 🌍 Planet-Earth

Un'AI che gira **in locale sul tuo PC** — privata 🔒, gratuita 💸, offline 🛫 —
con un'architettura pensata fin dall'inizio per scalare verso il cloud ☁️
quando ce n'è bisogno. Questo repository contiene una demo funzionante del
motore di inferenza locale, più la documentazione tecnica e di business per
portare l'idea a un vero prodotto.

> 🧪 Piccola ma vera: il modello incluso si addestra sul tuo computer in un
> paio di minuti e non scarica nulla da internet. Nessun account, nessuna
> API key, nessuna carta di credito. Solo tu, il tuo PC e la tua AI. 🤖✨

## 📑 Indice

- [🚀 Installazione](#-installazione)
- [🎮 Come testare le funzionalità](#-come-testare-le-funzionalità)
- [📦 Cosa contiene questo repository](#-cosa-contiene-questo-repository)
- [🏗️ Architettura in breve](#️-architettura-in-breve)
- [📚 Documentazione](#-documentazione)
- [🖥️ Requisiti](#️-requisiti)
- [🗂️ Struttura del progetto](#️-struttura-del-progetto)
- [🛣️ Roadmap](#️-roadmap)
- [📄 Licenza](#-licenza)

## 🚀 Installazione

### 1️⃣ Clona il repository

```bash
git clone https://github.com/ondasempre/planet-earth.git
cd planet-earth
```

### 2️⃣ Crea un ambiente virtuale Python

```bash
python3 -m venv .venv
source .venv/bin/activate      # su Windows: .venv\Scripts\activate
```

### 3️⃣ Installa le dipendenze

```bash
pip install -r requirements.txt
```

⏱️ Ci vuole un minuto o due, principalmente per scaricare PyTorch.

### 4️⃣ Addestra la tua prima AI locale 🎓

```bash
python -m local_ai.train
```

Vedrai la AI imparare in tempo reale, passo dopo passo:

```
Dispositivo: cpu | vocabolario: 48 caratteri | dati: 2752 token
step     1/3000 | train loss 3.955 | val loss 3.633 | 0.1s
step   200/3000 | train loss 1.956 | val loss 2.494 | 8.7s
...
Checkpoint salvato in checkpoints/microgpt.pt ✅
```

Ci vogliono circa **1-2 minuti su CPU**, nessuna GPU richiesta. 🎉 Fatto?
Hai appena addestrato una AI, interamente sul tuo computer!

### 🐳 In alternativa: installazione con Docker

```bash
docker build -t planet-earth-ai .
docker run -p 8000:8000 planet-earth-ai
```

(il container include già il modello pre-addestrato, pronto all'uso 🚀)

## 🎮 Come testare le funzionalità

Ci sono tre modi divertenti per giocare con la tua AI locale 👇

### 💬 1. Chat da terminale

```bash
python -m local_ai.cli
```

```
Planet-Earth — AI locale (digita 'exit' per uscire)

Tu> Planet-Earth
AI> Planet-Earth è un progetto che dimostra come sia possibile costruire...
```

Prova a scrivere qualsiasi cosa: la AI continuerà il testo a modo suo! 🤯

### 🌐 2. API HTTP locale

Avvia il server:

```bash
uvicorn local_ai.api:app --reload
```

Testa che sia vivo:

```bash
curl http://localhost:8000/health
# → {"status":"ok"} ✅
```

Chiedile di generare testo:

```bash
curl -X POST http://localhost:8000/v1/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Planet-Earth", "max_new_tokens": 100}'
```

Oppure apri **http://localhost:8000/docs** nel browser 🖱️ per una interfaccia
Swagger interattiva e provare l'API senza scrivere una riga di codice.

### ✅ 3. Test automatici

```bash
pip install pytest
pytest tests/ -v
```

```
tests/test_engine.py::test_local_engine_generates_text PASSED ✅
```

Verifica in automatico che il motore locale carichi il modello e generi
testo correttamente — utile dopo ogni modifica al codice. 🔧

### 🔁 Rigenerare/personalizzare il modello

Vuoi vedere come cambia la AI con più (o meno) addestramento? Modifica
`data/corpus.txt` con il tuo testo e rilancia:

```bash
python -m local_ai.train --iters 5000
```

## 📦 Cosa contiene questo repository

Una demo end-to-end di AI locale, scritta in Python/PyTorch, senza
dipendenze da servizi esterni:

- **`local_ai/model.py`** 🧠 — un piccolo Transformer decoder-only a livello
  di carattere ("MicroGPT"), addestrabile in pochi minuti su CPU.
- **`local_ai/train.py`** 🎓 — addestra il modello sul corpus locale
  (`data/corpus.txt`) e salva un checkpoint.
- **`local_ai/engine.py`** 🔌 — l'astrazione chiave del progetto: una singola
  interfaccia `InferenceEngine`, soddisfatta oggi da un motore locale e
  domani da un endpoint cloud scalabile, senza cambiare il resto del codice.
- **`local_ai/cli.py`** 💬 — chat da terminale con il motore locale.
- **`local_ai/api.py`** 🌐 — API HTTP (FastAPI) per integrare l'AI locale in
  altre applicazioni.
- **`Dockerfile`** 🐳 — containerizza il motore, primo passo verso il deploy
  su server o cluster.

> Il modello incluso è intenzionalmente piccolo e didattico: si addestra in
> pochi minuti su CPU e non richiede di scaricare pesi pre-addestrati da
> internet, così la demo funziona ovunque, anche offline. La stessa
> architettura (`InferenceEngine`) è pensata per ospitare, in un secondo
> momento, modelli locali più capaci (es. tramite Ollama/llama.cpp) o un
> vero endpoint cloud in produzione — vedi `docs/ARCHITECTURE.md`.

## 🏗️ Architettura in breve

```
Locale (oggi) 🖥️     Client → CLI/API locale → LocalMicroGPTEngine → modello sul disco
Cloud (scala) ☁️     Client → API gateway → RemoteScalableEngine → cluster K8s (vLLM/TGI) con GPU
```

Stessa interfaccia applicativa (`InferenceEngine.generate(prompt)`), motore
intercambiabile via configurazione (`AI_ENGINE=local` / `AI_ENGINE=remote`).
Dettagli completi, incluso un esempio di deployment Kubernetes con
autoscaling, in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## 📚 Documentazione

- **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)** 🏗️ — come si passa dal
  motore locale a un servizio cloud scalabile e multi-tenant: containerizzazione,
  Kubernetes, model serving (vLLM/TGI/Triton), autoscaling, osservabilità.
- **[`docs/BUSINESS_PROPOSAL.md`](docs/BUSINESS_PROPOSAL.md)** 💼 — proposta
  di business pensata per una startup: problema, soluzione, segmenti di
  mercato, modello di pricing a livelli, differenziazione competitiva, roadmap.

## 🖥️ Requisiti

- 🐍 Python 3.10+
- 💾 ~500 MB di spazio libero (dipendenze, principalmente PyTorch)
- 🚫🎮 Nessuna GPU necessaria per la demo locale (funziona benissimo su CPU)

## 🗂️ Struttura del progetto

```
planet-earth/
├── local_ai/
│   ├── model.py       # 🧠 architettura del modello (MicroGPT)
│   ├── tokenizer.py    # 🔤 tokenizer a livello di carattere
│   ├── train.py          # 🎓 script di addestramento locale
│   ├── engine.py           # 🔌 astrazione locale/cloud
│   ├── cli.py                # 💬 chat da terminale
│   └── api.py                  # 🌐 API HTTP locale
├── data/corpus.txt      # 📖 corpus di addestramento della demo
├── checkpoints/            # 💾 modello addestrato (generato da train.py)
├── docs/
│   ├── ARCHITECTURE.md   # 🏗️
│   └── BUSINESS_PROPOSAL.md   # 💼
├── tests/                        # ✅
├── Dockerfile                      # 🐳
└── requirements.txt
```

## 🛣️ Roadmap

- [x] 🧠 Motore di AI addestrabile ed eseguibile interamente in locale
- [x] 💬 CLI e API HTTP locali
- [x] 🐳 Containerizzazione (Dockerfile)
- [ ] 🦙 Integrazione con modelli locali più capaci (Llama/Mistral/Qwen via Ollama)
- [ ] 🖼️ Interfaccia web di chat
- [ ] 🔍 RAG (Retrieval-Augmented Generation) su documenti personali
- [ ] ☁️ Deployment cloud multi-tenant di riferimento (Kubernetes + vLLM)

## 📄 Licenza

Da definire.

---

Fatto con 🧠 + ☕ da chi crede che l'AI debba poter girare anche senza
internet. Buon divertimento! 🚀
