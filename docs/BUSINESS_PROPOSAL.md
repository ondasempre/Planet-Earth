# Proposta di business: Planet-Earth — AI locale-first, con percorso verso il cloud

## 1. Executive summary

Planet-Earth è una piattaforma di intelligenza artificiale **local-first**:
parte da un motore di AI che gira interamente sul computer dell'utente —
privato, gratuito, offline — e cresce, con la stessa interfaccia software,
fino a un servizio cloud scalabile e multi-tenant per clienti enterprise.

La demo tecnica inclusa in questo repository dimostra concretamente il
principio: un motore di inferenza addestrato ed eseguito in locale
(`local_ai/`), esposto tramite CLI e API HTTP, con un'astrazione
(`InferenceEngine`) che permette di sostituirlo con un servizio cloud
scalabile senza cambiare una riga di codice applicativo.

## 2. Il problema

Le aziende che vogliono adottare l'AI generativa oggi affrontano un trade-off:

- **API cloud di terze parti** (OpenAI, Anthropic, ecc.): rapide da integrare,
  ma comportano invio di dati a un fornitore esterno, costi variabili per
  token spesso difficili da prevedere, dipendenza totale dalla disponibilità
  e dalle policy del fornitore, e latenza di rete.
- **Dati sensibili**: settori regolamentati (sanità, finanza, legale,
  pubblica amministrazione, difesa) spesso non possono inviare dati a servizi
  cloud esterni per vincoli normativi (GDPR, HIPAA, dati classificati).
- **Ambienti offline o a bassa connettività**: filiali remote, dispositivi
  edge, ambienti industriali, che non possono contare su una API cloud
  sempre raggiungibile.
- **Costruire in proprio uno stack scalabile** (serving GPU, autoscaling,
  multi-tenancy) richiede competenze MLOps specialistiche che una startup
  early-stage spesso non ha ancora.

## 3. La soluzione

Un'unica piattaforma software con **due modalità dietro la stessa
interfaccia**:

1. **Modalità locale**: il motore di AI gira sul computer o server del
   cliente. Zero costi per token, privacy totale, funziona offline.
   Perfetta per sviluppo, prototipazione, clienti con vincoli normativi
   stringenti, o come prodotto "edge" a sé stante.
2. **Modalità cloud scalabile**: lo stesso contratto di interfaccia viene
   servito da un cluster con autoscaling, model serving professionale
   (vLLM/TGI/Triton) e isolamento multi-tenant, per clienti che vogliono
   un servizio gestito senza occuparsi dell'infrastruttura.

Il cliente — o lo sviluppatore che integra Planet-Earth — scrive il codice
una sola volta. Passa da locale a cloud cambiando una variabile di
configurazione, non l'architettura della propria applicazione. Il dettaglio
tecnico completo è in `docs/ARCHITECTURE.md`.

## 4. Segmenti di mercato e casi d'uso

| Segmento | Bisogno | Modalità |
|---|---|---|
| Sviluppatori e startup AI | Prototipare velocemente, senza costi cloud durante lo sviluppo | Locale (community, gratuita) |
| PMI con vincoli di budget | AI senza costi ricorrenti per token | Locale / self-hosted |
| Settori regolamentati (sanità, finanza, legale, PA) | Dati che non possono lasciare il perimetro aziendale | Locale/on-prem, o cloud enterprise dedicato |
| Aziende con sedi/edge offline | AI disponibile senza connettività costante | Locale/edge |
| Aziende in crescita con molti utenti | Servizio gestito, scalabile, senza gestire infrastruttura GPU | Cloud multi-tenant |

## 5. Modello di business

Modello **freemium ibrido**, in tre livelli:

1. **Community (gratuito, open source)** — motore locale, per sviluppatori e
   piccoli team. Genera adozione, community, feedback di prodotto.
2. **Pro (self-hosted / on-prem)** — supporto, modelli più capaci, strumenti
   di deploy containerizzato per i server dell'azienda cliente. Licenza o
   abbonamento annuale.
3. **Enterprise (cloud gestito, multi-tenant o dedicato)** — piattaforma
   cloud con SLA, isolamento dedicato, supporto prioritario, fine-tuning sui
   dati del cliente. Prezzo basato su utilizzo (token/richieste) + canone
   fisso per le garanzie di SLA e isolamento dedicato.

Questo modello è coerente con il percorso di crescita tecnica descritto in
`docs/ARCHITECTURE.md`: ogni livello di prezzo corrisponde a un gradino reale
dell'architettura (locale → containerizzato → cluster multi-tenant →
cluster dedicato), non a un semplice "cambio di targa" commerciale.

## 6. Differenziazione competitiva

| Alternativa | Limite | Vantaggio di Planet-Earth |
|---|---|---|
| API cloud proprietarie (OpenAI, ecc.) | Dati inviati a terzi, costo per token, nessuna modalità offline | Stesso prodotto funziona 100% locale e offline |
| Ollama / LM Studio (solo locale) | Ottimi per uso locale, ma nessun percorso nativo verso una piattaforma cloud multi-tenant per il cliente che cresce | Stessa interfaccia software dal laptop al cluster di produzione |
| Piattaforme MLOps enterprise (Triton, ecc. "nudi") | Potenti ma richiedono competenze specialistiche per essere integrate | Esperienza pronta all'uso, dalla demo locale al deployment gestito |

Il vantaggio difendibile non è il modello di AI in sé (sostituibile: Llama,
Mistral, Qwen o modelli proprietari), ma **l'astrazione architetturale** che
permette di sviluppare in locale e scalare in cloud senza riscrivere il
prodotto — riducendo il time-to-market e il rischio tecnico per i clienti.

## 7. Stato attuale e roadmap

**Oggi (MVP tecnico, in questo repository):**
- Motore di AI addestrabile ed eseguibile interamente in locale.
- Integrazione con Ollama per eseguire in locale veri modelli open source
  (Llama, Mistral, Qwen, ...), con selezione automatica del motore.
- CLI di chat e API HTTP locale, containerizzata con Docker.
- Astrazione del motore già pronta per puntare a un endpoint cloud.

**Prossimi passi:**
- [ ] Interfaccia web di chat.
- [ ] Retrieval-Augmented Generation su documenti del cliente.
- [ ] Servizio cloud gestito (beta chiusa): deployment su Kubernetes con
      vLLM, autenticazione multi-tenant, dashboard di utilizzo e billing.
- [ ] Pilot con 2-3 clienti in settori regolamentati per validare il livello
      Enterprise.

## 8. Richiesta / prossimi passi per una startup interessata

Per portare questa proposta da MVP tecnico a prodotto pronto per il mercato,
i passi successivi tipici sono:
1. Validare 2-3 casi d'uso con clienti pilota (locale o self-hosted).
2. Costruire il livello cloud gestito (infrastruttura Kubernetes + billing).
3. Definire pricing definitivo per fascia Pro/Enterprise in base ai pilot.
