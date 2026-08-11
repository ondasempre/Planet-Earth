# Planet-Earth

Un progetto per costruire e far girare una AI **in locale sul proprio PC**, senza dipendere da servizi cloud esterni: privacy dei dati, nessun costo per token, funzionamento anche offline.

## Indice

- [Obiettivo del progetto](#obiettivo-del-progetto)
- [Perché una AI locale](#perché-una-ai-locale)
- [Requisiti hardware](#requisiti-hardware)
- [Requisiti software](#requisiti-software)
- [Installazione](#installazione)
- [Utilizzo](#utilizzo)
- [Struttura del progetto](#struttura-del-progetto)
- [Modelli supportati](#modelli-supportati)
- [Roadmap](#roadmap)
- [Contribuire](#contribuire)
- [Licenza](#licenza)

## Obiettivo del progetto

Planet-Earth nasce per rendere semplice l'esecuzione di modelli di intelligenza artificiale direttamente sul proprio computer, senza inviare dati a server terzi. L'idea è avere un ambiente riproducibile che permetta di:

- scaricare ed eseguire modelli open source (LLM, modelli di visione, audio, ecc.);
- interagire con l'AI tramite interfaccia a riga di comando e/o web locale;
- mantenere il pieno controllo su dati, prompt e output;
- funzionare anche senza connessione internet, una volta scaricato il modello.

## Perché una AI locale

- **Privacy**: nessun dato lascia il tuo computer.
- **Costo zero per l'uso**: nessuna fattura a consumo/token dopo il setup iniziale.
- **Offline**: una volta scaricato il modello, funziona anche senza rete.
- **Controllo**: puoi scegliere, modificare e versionare i modelli che usi.
- **Apprendimento**: ottimo modo per capire come funzionano davvero gli LLM.

## Requisiti hardware

I requisiti dipendono dalla dimensione del modello scelto:

| Dimensione modello | RAM consigliata | GPU | Note |
|---|---|---|---|
| ~3B parametri | 8 GB | non necessaria | va bene anche su CPU |
| ~7-8B parametri | 16 GB | consigliata (6+ GB VRAM) | usabile su CPU ma più lento |
| ~13B parametri | 32 GB | consigliata (8+ GB VRAM) | |
| 30B+ parametri | 64 GB+ | necessaria (16+ GB VRAM) | uso avanzato |

> I modelli quantizzati (es. formato GGUF a 4/5 bit) riducono molto i requisiti di RAM/VRAM a scapito di una piccola perdita di qualità.

## Requisiti software

- Sistema operativo: Windows, macOS o Linux
- [Ollama](https://ollama.com) oppure [LM Studio](https://lmstudio.ai) oppure [llama.cpp](https://github.com/ggerganov/llama.cpp) come motore di inferenza
- Python 3.10+ (se si usano script/interfacce custom)
- Git

## Installazione

Esempio con **Ollama** (il metodo più semplice per iniziare):

```bash
# 1. Installa Ollama (Linux/macOS)
curl -fsSL https://ollama.com/install.sh | sh

# 2. Scarica un modello
ollama pull llama3.2

# 3. Avvia una conversazione
ollama run llama3.2
```

Clona questo repository per gli script e le configurazioni del progetto:

```bash
git clone https://github.com/ondasempre/planet-earth.git
cd planet-earth
```

## Utilizzo

Dopo l'installazione puoi:

- interagire con il modello via terminale (`ollama run <modello>`);
- esporre un'API locale compatibile OpenAI per collegare altre applicazioni;
- usare un'interfaccia web locale (es. [Open WebUI](https://github.com/open-webui/open-webui)) per una chat simile a ChatGPT ma completamente offline.

## Struttura del progetto

```
planet-earth/
├── README.md
├── models/        # configurazioni/riferimenti ai modelli utilizzati
├── scripts/        # script di setup e automazione
└── docs/            # documentazione aggiuntiva
```

> La struttura verrà popolata man mano che il progetto cresce.

## Modelli supportati

Il progetto è pensato per essere agnostico rispetto al modello. Alcuni punti di partenza consigliati:

- **Llama 3.x** (Meta) — generico, buon compromesso qualità/dimensione
- **Mistral / Mixtral** — leggero e performante
- **Phi** (Microsoft) — molto compatto, adatto a hardware limitato
- **Gemma** (Google) — leggero, buone prestazioni
- **Qwen** — ottimo supporto multilingua

## Roadmap

- [ ] Script di setup automatico (Ollama + modello di default)
- [ ] Interfaccia web locale integrata
- [ ] Supporto RAG (Retrieval-Augmented Generation) su documenti personali
- [ ] Supporto memoria/contesto persistente tra le sessioni
- [ ] Guida al fine-tuning locale

## Contribuire

I contributi sono benvenuti! Apri una issue o una pull request con le tue proposte.

## Licenza

Da definire.
