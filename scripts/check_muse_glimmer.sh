#!/usr/bin/env bash
#
# Verifica se Muse Glimmer e' installato e funzionante su QUESTA macchina.
#
# Controlla entrambi i percorsi di installazione (Ollama e pesi Hugging Face),
# prova una generazione reale e stampa un verdetto. Non scarica nulla.
#
# Uso:
#   ./scripts/check_muse_glimmer.sh
#   ./scripts/check_muse_glimmer.sh --no-generate    # solo presenza, nessuna inferenza

set -uo pipefail

OLLAMA_HOST="${OLLAMA_HOST:-http://localhost:11434}"
MUSE_GLIMMER_DIR="${MUSE_GLIMMER_DIR:-models/muse-glimmer}"
HF_CACHE="${HF_HOME:-$HOME/.cache/huggingface}/hub"
DO_GENERATE=1

[ "${1:-}" = "--no-generate" ] && DO_GENERATE=0

ok()   { printf '\033[1;32m[ok]\033[0m   %s\n' "$*"; }
no()   { printf '\033[1;31m[no]\033[0m   %s\n' "$*"; }
info() { printf '\033[1;34m[..]\033[0m   %s\n' "$*"; }

FOUND_OLLAMA_TAG=""
FOUND_WEIGHTS=""

echo "Verifica Muse Glimmer su $(hostname) — $(uname -s) $(uname -m)"
echo

# --- Memoria ----------------------------------------------------------------

case "$(uname -s)" in
  Darwin) RAM_GB="$(sysctl -n hw.memsize 2>/dev/null | awk '{printf "%d", $1/1024/1024/1024}')" ;;
  Linux)  RAM_GB="$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo 2>/dev/null)" ;;
  *)      RAM_GB="" ;;
esac
[ -n "$RAM_GB" ] && info "Memoria di sistema: ${RAM_GB} GB (consigliati: 24 GB quantizzato, 64 GB BF16)"

# --- Percorso 1: Ollama -----------------------------------------------------

echo
echo "-- Ollama --"
if ! command -v ollama >/dev/null 2>&1; then
  no "Ollama non installato (nessun binario 'ollama' nel PATH)"
elif ! curl -fsS --max-time 5 "${OLLAMA_HOST%/}/api/tags" >/dev/null 2>&1; then
  no "Ollama installato ma il server non risponde su ${OLLAMA_HOST}"
  info "Avvialo con 'ollama serve' (Linux) o aprendo l'app Ollama (macOS)"
else
  ok "Server Ollama attivo su ${OLLAMA_HOST}"
  TAGS="$(ollama list 2>/dev/null | awk 'NR>1 {print $1}')"
  FOUND_OLLAMA_TAG="$(printf '%s\n' "$TAGS" | grep -i '^muse-glimmer' | head -1)"
  if [ -n "$FOUND_OLLAMA_TAG" ]; then
    ok "Muse Glimmer presente in Ollama: ${FOUND_OLLAMA_TAG}"
    ollama list 2>/dev/null | awk 'NR==1 || tolower($1) ~ /^muse-glimmer/'
  else
    no "Nessun modello 'muse-glimmer' fra quelli scaricati in Ollama"
    [ -n "$TAGS" ] && info "Modelli presenti: $(printf '%s' "$TAGS" | tr '\n' ' ')"
  fi
fi

# --- Percorso 2: pesi Hugging Face / GGUF locali ----------------------------

echo
echo "-- Pesi sul disco --"
HF_DIRS="$(find "$HF_CACHE" -maxdepth 1 -type d -iname '*Muse-Glimmer*' 2>/dev/null)"
if [ -n "$HF_DIRS" ]; then
  while IFS= read -r d; do
    [ -z "$d" ] && continue
    ok "Cache Hugging Face: $(basename "$d") ($(du -sh "$d" 2>/dev/null | cut -f1))"
    FOUND_WEIGHTS="yes"
  done <<EOF
$HF_DIRS
EOF
else
  no "Nessun repo Muse-Glimmer nella cache Hugging Face (${HF_CACHE})"
fi

GGUFS="$(find "$MUSE_GLIMMER_DIR" -name '*.gguf' 2>/dev/null)"
if [ -n "$GGUFS" ]; then
  while IFS= read -r f; do
    [ -z "$f" ] && continue
    ok "GGUF locale: ${f} ($(du -h "$f" 2>/dev/null | cut -f1))"
    FOUND_WEIGHTS="yes"
  done <<EOF
$GGUFS
EOF
else
  no "Nessun file .gguf in ${MUSE_GLIMMER_DIR}/"
fi

# --- Prova funzionale -------------------------------------------------------

echo
echo "-- Prova di generazione --"
if [ "$DO_GENERATE" = "0" ]; then
  info "Saltata (--no-generate)"
elif [ -z "$FOUND_OLLAMA_TAG" ]; then
  info "Saltata: nessun modello servito da Ollama da interrogare"
else
  info "Interrogo ${FOUND_OLLAMA_TAG} (il primo caricamento in memoria puo' richiedere minuti)..."
  RESPONSE="$(
    curl -fsS --max-time 600 "${OLLAMA_HOST%/}/api/generate" \
      -H 'Content-Type: application/json' \
      -d "{\"model\": \"${FOUND_OLLAMA_TAG}\", \"prompt\": \"Rispondi con una sola parola: ciao\", \"stream\": false, \"options\": {\"num_predict\": 16}}" 2>&1
  )"
  if printf '%s' "$RESPONSE" | grep -q '"response"'; then
    ok "Il modello risponde:"
    printf '%s\n' "$RESPONSE" | sed -n 's/.*"response":"\([^"]*\)".*/       \1/p'
  else
    no "Il modello non ha risposto:"
    printf '       %s\n' "$RESPONSE" | head -5
  fi
fi

# --- Verdetto ---------------------------------------------------------------

echo
echo "-- Verdetto --"
if [ -n "$FOUND_OLLAMA_TAG" ]; then
  echo "Muse Glimmer e' installato e servito da Ollama. Per usarlo:"
  echo "    export AI_ENGINE=muse-glimmer"
  echo "    export MUSE_GLIMMER_MODEL=${FOUND_OLLAMA_TAG}"
  echo "    python -m local_ai.cli"
elif [ -n "$FOUND_WEIGHTS" ]; then
  echo "I pesi sono sul disco ma nessun server li sta servendo."
  echo "Con llama.cpp:  llama-server -m <file>.gguf -c 8192 --port 8080"
  echo "poi:            export AI_ENGINE=remote AI_REMOTE_ENDPOINT=http://localhost:8080"
  echo "Nota: i pesi BF16 (meta-models/Muse-Glimmer-30B) pesano ~60 GB in memoria;"
  echo "per una macchina sotto i 64 GB usa il repo -GGUF quantizzato."
else
  echo "Muse Glimmer NON risulta installato su questa macchina."
  echo "Per installarlo:  ./scripts/install_muse_glimmer.sh"
fi
