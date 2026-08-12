#!/usr/bin/env bash
#
# Installa Muse Glimmer (Meta, 30B, Apache 2.0) per l'uso locale con Planet-Earth.
#
# Il modello viene scaricato ed eseguito interamente sulla tua macchina:
# nessun prompt lascia il PC. Lo script verifica i prerequisiti, sceglie il
# build giusto per la piattaforma, scarica i pesi e verifica che rispondano.
#
# Due percorsi di installazione:
#
#   --source ollama   (default) Ollama scarica ed esegue il modello.
#                     Poi: AI_ENGINE=muse-glimmer
#   --source hf       Pesi GGUF ufficiali da Hugging Face
#                     (meta-models/Muse-Glimmer-30B-GGUF), da servire con
#                     llama.cpp. Poi: AI_ENGINE=remote verso llama-server locale.
#
# Uso:
#   ./scripts/install_muse_glimmer.sh
#   ./scripts/install_muse_glimmer.sh --model muse-glimmer:30b-mlx
#   ./scripts/install_muse_glimmer.sh --source hf
#   ./scripts/install_muse_glimmer.sh --source hf --quant Q4_K_M
#
# Variabili d'ambiente:
#   MUSE_GLIMMER_MODEL   tag Ollama da scaricare (default: scelto per piattaforma)
#   OLLAMA_HOST          endpoint di Ollama (default: http://localhost:11434)
#   MUSE_GLIMMER_DIR     cartella di download dei GGUF (default: ./models/muse-glimmer)
#   SKIP_RAM_CHECK=1     salta il controllo di memoria

set -euo pipefail

OLLAMA_HOST="${OLLAMA_HOST:-http://localhost:11434}"
HF_REPO="meta-models/Muse-Glimmer-30B-GGUF"
MUSE_GLIMMER_DIR="${MUSE_GLIMMER_DIR:-models/muse-glimmer}"
RECOMMENDED_GB=24

SOURCE="ollama"
MODEL=""
QUANT="Q4_K_M"

info()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn()  { printf '\033[1;33m!!\033[0m  %s\n' "$*" >&2; }
error() { printf '\033[1;31mxx\033[0m  %s\n' "$*" >&2; }

usage() {
  sed -n '3,27p' "$0" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --source) SOURCE="${2:?--source richiede un valore: ollama|hf}"; shift 2 ;;
    --model)  MODEL="${2:?--model richiede un valore}"; shift 2 ;;
    --quant)  QUANT="${2:?--quant richiede un valore, es. Q4_K_M}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) error "Argomento sconosciuto: $1"; usage >&2; exit 2 ;;
  esac
done

case "$SOURCE" in
  ollama|hf) ;;
  *) error "--source deve essere 'ollama' oppure 'hf' (ricevuto: $SOURCE)"; exit 2 ;;
esac

# --- Memoria disponibile ----------------------------------------------------

total_ram_gb() {
  case "$(uname -s)" in
    Darwin) sysctl -n hw.memsize 2>/dev/null | awk '{printf "%d", $1/1024/1024/1024}' ;;
    Linux)  awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo 2>/dev/null ;;
    *)      echo "" ;;
  esac
}

check_ram() {
  [ "${SKIP_RAM_CHECK:-0}" = "1" ] && return 0

  local ram_gb reply
  ram_gb="$(total_ram_gb || true)"
  [ -n "$ram_gb" ] && [ "$ram_gb" -gt 0 ] 2>/dev/null || return 0

  if [ "$ram_gb" -ge "$RECOMMENDED_GB" ]; then
    info "Memoria rilevata: ${ram_gb} GB — sufficiente."
    return 0
  fi

  warn "Rilevati ${ram_gb} GB di memoria; per Muse Glimmer 30B quantizzato se ne"
  warn "consigliano almeno ${RECOMMENDED_GB} GB (32 GB per le quantizzazioni dinamiche,"
  warn "64 GB per la precisione piena). Con meno memoria il modello gira comunque,"
  warn "ma con offload su disco e quindi molto piu' lentamente."
  warn "Alternativa leggera: AI_ENGINE=ollama con un modello piccolo (es. llama3.2)."
  printf 'Procedo comunque con il download? [y/N] '
  read -r reply </dev/tty || reply="n"
  case "$reply" in
    [yY]*) return 0 ;;
    *) info "Interrotto."; exit 0 ;;
  esac
}

# --- Percorso 1: Ollama -----------------------------------------------------

default_ollama_model() {
  # Su Apple Silicon Ollama serve Muse Glimmer tramite il motore MLX.
  if [ "$(uname -s)" = "Darwin" ] && [ "$(uname -m)" = "arm64" ]; then
    echo "muse-glimmer:30b-mlx"
  else
    echo "muse-glimmer:30b"
  fi
}

install_via_ollama() {
  local model response
  model="${MODEL:-${MUSE_GLIMMER_MODEL:-$(default_ollama_model)}}"

  if ! command -v ollama >/dev/null 2>&1; then
    error "Ollama non e' installato: e' lui a eseguire Muse Glimmer in locale."
    cat >&2 <<'EOF'

Installalo e poi rilancia questo script:

  macOS / Windows : scarica l'installer da https://ollama.com/download
  Linux           : curl -fsSL https://ollama.com/install.sh | sh

In alternativa, senza installare nulla sul sistema, usa il container:

  docker compose up -d ollama
  docker compose exec ollama ollama pull muse-glimmer:30b

Oppure scarica i pesi ufficiali da Hugging Face:

  ./scripts/install_muse_glimmer.sh --source hf

EOF
    return 1
  fi

  if ! curl -fsS --max-time 5 "${OLLAMA_HOST%/}/api/tags" >/dev/null 2>&1; then
    error "Il server Ollama non risponde su ${OLLAMA_HOST}."
    echo "Avvialo (macOS: apri l'app Ollama; Linux: 'ollama serve' oppure" >&2
    echo "'systemctl start ollama') e rilancia questo script." >&2
    return 1
  fi

  check_ram

  info "Scarico ${model} (una tantum, diversi GB)..."
  ollama pull "$model"

  info "Verifico il modello con una generazione di prova..."
  response="$(
    curl -fsS --max-time 600 "${OLLAMA_HOST%/}/api/generate" \
      -H 'Content-Type: application/json' \
      -d "{\"model\": \"${model}\", \"prompt\": \"Rispondi con una sola parola: ciao\", \"stream\": false, \"options\": {\"num_predict\": 16}}"
  )"

  if ! printf '%s' "$response" | grep -q '"response"'; then
    error "Il modello e' stato scaricato ma la generazione di prova non ha risposto:"
    printf '%s\n' "$response" >&2
    return 1
  fi

  info "Muse Glimmer risponde correttamente."

  cat <<EOF

Fatto. Per usare Muse Glimmer in Planet-Earth:

  export AI_ENGINE=muse-glimmer
  export MUSE_GLIMMER_MODEL=${model}   # opzionale: e' gia' il default su questa macchina

  python -m local_ai.cli                # chat da terminale
  uvicorn local_ai.api:app --reload     # API HTTP locale

Tutto resta sulla tua macchina: nessun prompt viene inviato a servizi esterni.
EOF
}

# --- Percorso 2: pesi ufficiali da Hugging Face (GGUF + llama.cpp) ----------

install_via_hf() {
  local pattern

  if ! command -v hf >/dev/null 2>&1 && ! command -v huggingface-cli >/dev/null 2>&1; then
    error "CLI di Hugging Face non trovata."
    echo "Installala con:  pip install -U 'huggingface_hub[cli]'" >&2
    return 1
  fi

  check_ram

  pattern="*${QUANT}*.gguf"
  info "Scarico ${HF_REPO} (${QUANT}) in ${MUSE_GLIMMER_DIR}/ ..."
  mkdir -p "$MUSE_GLIMMER_DIR"

  if command -v hf >/dev/null 2>&1; then
    hf download "$HF_REPO" --include "$pattern" --local-dir "$MUSE_GLIMMER_DIR"
  else
    huggingface-cli download "$HF_REPO" --include "$pattern" --local-dir "$MUSE_GLIMMER_DIR"
  fi

  local gguf
  gguf="$(find "$MUSE_GLIMMER_DIR" -name '*.gguf' -print -quit)"
  if [ -z "$gguf" ]; then
    error "Nessun file .gguf scaricato: la quantizzazione '${QUANT}' esiste in ${HF_REPO}?"
    echo "Elenco delle quantizzazioni disponibili: https://huggingface.co/${HF_REPO}" >&2
    return 1
  fi

  info "Pesi pronti: ${gguf}"

  cat <<EOF

I pesi GGUF ufficiali sono sul disco. Servili con llama.cpp, che espone una
API compatibile OpenAI in locale:

  # una tantum, se non hai llama.cpp
  curl -LsSf https://llama.app/install.sh | sh

  llama-server -m ${gguf} -c 8192 --port 8080

Poi punta Planet-Earth al server locale (nonostante il nome, 'remote' qui
significa solo "dietro un endpoint HTTP": il server gira sul tuo PC):

  export AI_ENGINE=remote
  export AI_REMOTE_ENDPOINT=http://localhost:8080

  python -m local_ai.cli
  uvicorn local_ai.api:app --reload

Altri repository ufficiali del modello:
  meta-models/Muse-Glimmer-30B                # pesi BF16 completi
  meta-models/Muse-Glimmer-30B-GGUF           # quantizzazioni per llama.cpp
  meta-models/Muse-Glimmer-30B-ExecuTorch-PTE # build ExecuTorch per mobile/edge
  meta-models/Muse-Glimmer-30B-assistant      # variante assistant
EOF
}

case "$SOURCE" in
  ollama) install_via_ollama ;;
  hf)     install_via_hf ;;
esac
