# Architettura: dal PC locale al cloud scalabile

Questo documento descrive come l'architettura della demo locale di Planet-Earth
sia pensata, fin dall'inizio, per crescere fino a un servizio cloud
multi-tenant su larga scala — senza riscritture.

## 1. Principio guida: un'unica interfaccia, motori intercambiabili

Tutta l'applicazione (CLI, API HTTP) parla con un'unica interfaccia,
`InferenceEngine` (`local_ai/engine.py`):

```python
class InferenceEngine(Protocol):
    def generate(self, prompt: str, max_new_tokens: int = 200) -> str: ...
```

Nella demo, questa interfaccia è soddisfatta da `LocalMicroGPTEngine`: un
piccolo modello Transformer addestrato e mai uscito dal disco dell'utente.
Per un'AI privata più capace, sempre locale, la stessa interfaccia è
soddisfatta da `OllamaEngine`, che parla con un modello (Llama, Mistral,
Qwen, ...) servito da [Ollama](https://ollama.com) sulla stessa macchina.
In produzione, la stessa interfaccia è soddisfatta da `RemoteScalableEngine`,
che chiama un endpoint HTTP scalabile. **Il codice applicativo (CLI, API,
eventuale frontend) non cambia**: cambia solo la configurazione
(`AI_ENGINE=local` vs `AI_ENGINE=ollama` vs `AI_ENGINE=remote`).

Questo è il punto centrale della proposta tecnica: sviluppo locale gratuito e
privato, stesso contratto di interfaccia in produzione su cloud.

## 2. Modalità locale (oggi, nella demo)

```
Utente → CLI / API locale (FastAPI, un processo) → LocalMicroGPTEngine → modello sul disco
```

- Un solo processo, nessuna rete esterna necessaria dopo l'installazione.
- Il modello è piccolo e addestrabile in pochi minuti su CPU (vedi `local_ai/train.py`).
- Perfetto per: sviluppo, test, privacy totale, ambienti offline o air-gapped,
  settori regolamentati (sanità, finanza, legale, difesa).

## 2bis. Un'AI privata più capace: `OllamaEngine`

```
Utente → CLI / API locale (FastAPI) → OllamaEngine → Ollama (localhost:11434) → modello sul disco
```

Stesso principio della modalità locale — nessun dato lascia la macchina —
ma con modelli open source molto più capaci del MicroGPT didattico (Llama,
Mistral, Qwen, ...), scaricati e gestiti da [Ollama](https://ollama.com).
Ollama espone una API HTTP locale minimale (`POST /api/generate`);
`OllamaEngine` (`local_ai/engine.py`) la chiama e restituisce il testo
generato, dietro la stessa interfaccia `InferenceEngine` usata da
`LocalMicroGPTEngine`. Attivabile con `AI_ENGINE=ollama` (vedi README),
oppure con `docker compose up`, che avvia Ollama e l'API già collegati.

## 2ter. Un'AI agentica sul dispositivo: `MuseGlimmerEngine`

```
Utente → CLI / API locale (FastAPI) → MuseGlimmerEngine → Ollama → Muse Glimmer 30B sul disco
```

Il gradino più alto della modalità locale: [Muse Glimmer](https://research.meta.ai/blog/introducing-muse-glimmer-open-agentic-model),
il modello open-weight da 30B di Meta (Apache 2.0) progettato per carichi
agentici on-device — multimodale, contesto oltre 128K token, function
calling nativo. Tecnicamente è servito dalla stessa API di Ollama, quindi
`MuseGlimmerEngine` è una specializzazione di `OllamaEngine` che cambia
solo i default: tag del modello scelto per piattaforma, finestra di
contesto più ampia, timeout più generoso. Attivabile con
`AI_ENGINE=muse-glimmer`; installazione con
`./scripts/install_muse_glimmer.sh` (vedi [`MUSE_GLIMMER.md`](MUSE_GLIMMER.md)).

In alternativa i pesi GGUF ufficiali possono essere serviti da llama.cpp,
che espone una API compatibile OpenAI: in quel caso è `RemoteScalableEngine`
a parlarci, puntato a `localhost` — lo stesso codice che in produzione
punta a un cluster vLLM. È la dimostrazione concreta del punto
architetturale di questo progetto: cambia il motore, non l'applicazione.

## 3. Primo passo di scala: containerizzazione

Il `Dockerfile` incluso impacchetta lo stesso motore in un'immagine
container. Questo è il ponte tra "gira sul mio PC" e "gira ovunque":

```
docker build -t planet-earth-ai .
docker run -p 8000:8000 planet-earth-ai
```

La stessa immagine può girare su un laptop, su un server aziendale on-prem,
o come pod in un cluster Kubernetes.

## 4. Scala orizzontale: da un container a un cluster

Quando il traffico cresce oltre quello che una singola macchina può gestire,
il motore di inferenza viene sostituito (dietro la stessa interfaccia) da un
servizio di **model serving** professionale:

- **vLLM** o **NVIDIA Triton Inference Server** o **Hugging Face TGI**:
  gestiscono batching continuo delle richieste, uso efficiente della GPU,
  quantizzazione, streaming dei token.
- **Kubernetes** orchestra le repliche del servizio di inferenza, con
  autoscaling orizzontale (HPA) basato su metriche di utilizzo GPU/coda
  richieste (es. tramite KEDA), su node pool dedicati con GPU.
- Un **API gateway / load balancer** (es. Envoy, NGINX Ingress) distribuisce
  il traffico e gestisce autenticazione, rate limiting, quote per cliente.

Esempio semplificato di deployment Kubernetes per il motore di inferenza:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inference-engine
spec:
  replicas: 3
  selector:
    matchLabels:
      app: inference-engine
  template:
    metadata:
      labels:
        app: inference-engine
    spec:
      containers:
        - name: inference-engine
          image: registry.example.com/planet-earth-inference:latest
          resources:
            limits:
              nvidia.com/gpu: 1
          ports:
            - containerPort: 8000
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inference-engine-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inference-engine
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

In produzione la metrica di scala tipicamente non è la CPU ma la profondità
della coda di richieste o la latenza p95, per reagire ai picchi prima che gli
utenti percepiscano rallentamenti.

## 5. Multi-tenancy e isolamento

Per servire più clienti (tipico di un prodotto SaaS B2B):

- **Isolamento logico**: ogni richiesta porta un `tenant_id`; quote, rate
  limit e billing sono applicati per tenant a livello di gateway.
- **Isolamento dei dati**: nessun prompt o output di un cliente è mai usato
  per servire un altro cliente; storage e log separati per tenant.
- **Isolamento fisico opzionale** per i clienti enterprise che lo richiedono
  (namespace Kubernetes dedicato, o cluster/VPC dedicato — vedi anche
  `docs/BUSINESS_PROPOSAL.md`, livello "Enterprise").

## 6. Osservabilità e affidabilità

- Metriche (Prometheus) su latenza, throughput, utilizzo GPU, error rate.
- Dashboard (Grafana) e alerting su SLA (es. p95 < 2s).
- Tracing distribuito per capire dove il tempo viene speso lungo la catena
  gateway → coda → motore di inferenza.
- Health check (`/health`, già presente nella demo) usati dal load balancer
  e da Kubernetes per il readiness/liveness probe.

## 7. Modelli: dal MicroGPT didattico ai modelli di produzione

Il modello della demo (`local_ai/model.py`) è intenzionalmente piccolo e
a livello di carattere: si addestra in pochi minuti su CPU e non richiede
di scaricare pesi pre-addestrati, così la demo funziona ovunque, anche
offline. In produzione, `RemoteScalableEngine` punterebbe a un servizio che
carica modelli open source (Llama, Mistral, Qwen, ecc.) o modelli
proprietari fine-tuned sui dati del cliente, serviti tramite vLLM/TGI/Triton.
L'interfaccia applicativa resta identica.

## 8. Riepilogo del percorso di scala

| Fase | Dove gira | Motore | Scala |
|---|---|---|---|
| Sviluppo / demo | PC dell'utente | `LocalMicroGPTEngine` | 1 utente |
| AI privata, uso reale | PC dell'utente, via Ollama | `OllamaEngine` | 1 utente |
| AI agentica on-device | PC dell'utente, Muse Glimmer 30B | `MuseGlimmerEngine` | 1 utente |
| Piccolo team / self-hosted | Server aziendale, container Docker | stesso motore, containerizzato | decine di utenti |
| Prodotto cloud | Kubernetes, GPU dedicate | vLLM/TGI/Triton dietro `RemoteScalableEngine` | migliaia di utenti, multi-tenant |
| Enterprise | Cluster/VPC dedicato per cliente | come sopra, isolamento fisico | SLA dedicati |
