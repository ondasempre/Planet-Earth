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

Tre implementazioni concrete soddisfano questa interfaccia, a complessità
crescente:

- `LocalMicroGPTEngine` — il modello didattico incluso nel repository,
  addestrato e mai uscito dal disco dell'utente.
- `OllamaEngine` — un vero LLM (Llama, Mistral, Qwen, ...) servito da
  [Ollama](https://ollama.com) in esecuzione sul PC dell'utente, via la sua
  API HTTP locale (`http://localhost:11434`). Stessa privacy del motore
  didattico, ma qualità di produzione.
- `RemoteScalableEngine` — un endpoint HTTP scalabile in cloud.

**Il codice applicativo (CLI, API, eventuale frontend) non cambia** al
variare del motore: cambia solo la configurazione
(`AI_ENGINE=auto|ollama|microgpt|remote`). Il valore di default, `auto`,
usa Ollama se lo trova in esecuzione e ripiega altrimenti sul motore
didattico — così la demo funziona sia con sia senza Ollama installato.

Questo è il punto centrale della proposta tecnica: sviluppo locale gratuito e
privato, stesso contratto di interfaccia in produzione su cloud.

## 2. Modalità locale, didattica (oggi, nella demo "zero dipendenze")

```
Utente → CLI / API locale (FastAPI, un processo) → LocalMicroGPTEngine → modello sul disco
```

- Un solo processo, nessuna rete esterna necessaria dopo l'installazione.
- Il modello è piccolo e addestrabile in pochi minuti su CPU (vedi `local_ai/train.py`).
- Perfetto per: sviluppo, test, privacy totale, ambienti offline o air-gapped,
  settori regolamentati (sanità, finanza, legale, difesa), o semplicemente
  per capire come funziona la pipeline senza installare nient'altro.

## 2bis. Modalità locale, con un vero LLM (Ollama)

```
Utente → CLI / API locale (FastAPI, un processo) → OllamaEngine → Ollama (localhost:11434) → Llama/Mistral/Qwen/...
```

- Stessa privacy e stesso funzionamento offline della modalità didattica,
  ma con la qualità di un vero modello linguistico di grandi dimensioni.
- Ollama gestisce lui stesso il download, la quantizzazione e il serving
  locale del modello scelto (`ollama pull <modello>`).
- `OllamaEngine` (`local_ai/engine.py`) è un client HTTP verso l'API REST di
  Ollama (`POST /api/generate`): nessuna dipendenza aggiuntiva oltre a
  `httpx`, già presente nel progetto.
- Questo è, di fatto, l'MVP della "modalità locale di prodotto": l'utente
  installa Ollama una volta, sceglie il modello che preferisce, e il resto
  dell'applicazione (CLI, API) funziona senza modifiche.

## 3. Primo passo di scala: containerizzazione

Il `Dockerfile` incluso impacchetta lo stesso motore in un'immagine
container. Questo è il ponte tra "gira sul mio PC" e "gira ovunque":

```
docker build -t planet-earth-ai .
docker run -p 8000:8000 planet-earth-ai
```

La stessa immagine può girare su un laptop, su un server aziendale on-prem,
o come pod in un cluster Kubernetes.

> Nota: il `Dockerfile` incluso containerizza il motore didattico
> (`AI_ENGINE=microgpt`), perché è autosufficiente. Anche Ollama offre
> un'immagine Docker ufficiale (`ollama/ollama`): per una modalità locale
> "vero LLM" completamente containerizzata è sufficiente eseguire i due
> container insieme (es. con docker-compose) e puntare `OLLAMA_HOST` al
> servizio Ollama.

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
offline. `OllamaEngine` sostituisce questo modello giocattolo con un vero
LLM open source (Llama, Mistral, Qwen, ecc.), scaricato e servito da Ollama
sullo stesso PC. In produzione, `RemoteScalableEngine` punta invece a un
servizio che carica gli stessi modelli open source, o modelli proprietari
fine-tuned sui dati del cliente, serviti tramite vLLM/TGI/Triton su un
cluster con GPU dedicate. L'interfaccia applicativa resta identica in tutti
e tre i casi.

## 8. Riepilogo del percorso di scala

| Fase | Dove gira | Motore | Scala |
|---|---|---|---|
| Sviluppo / demo didattica | PC dell'utente | `LocalMicroGPTEngine` | 1 utente |
| Uso locale reale | PC dell'utente + Ollama | `OllamaEngine` | 1 utente, qualità da vero LLM |
| Piccolo team / self-hosted | Server aziendale, container Docker | motore containerizzato (microgpt o Ollama in container) | decine di utenti |
| Prodotto cloud | Kubernetes, GPU dedicate | vLLM/TGI/Triton dietro `RemoteScalableEngine` | migliaia di utenti, multi-tenant |
| Enterprise | Cluster/VPC dedicato per cliente | come sopra, isolamento fisico | SLA dedicati |
