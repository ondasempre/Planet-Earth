"""Addestra MicroGPT sul corpus locale (data/corpus.txt) e salva un checkpoint.

Uso:
    python -m local_ai.train
    python -m local_ai.train --iters 3000 --corpus data/corpus.txt
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import torch

from local_ai.model import MicroGPT, MicroGPTConfig
from local_ai.tokenizer import CharTokenizer

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CORPUS = ROOT / "data" / "corpus.txt"
DEFAULT_CHECKPOINT = ROOT / "checkpoints" / "microgpt.pt"
DEFAULT_VOCAB = ROOT / "checkpoints" / "vocab.json"


def get_batch(data: torch.Tensor, block_size: int, batch_size: int, device: str):
    ix = torch.randint(len(data) - block_size - 1, (batch_size,))
    x = torch.stack([data[i : i + block_size] for i in ix])
    y = torch.stack([data[i + 1 : i + block_size + 1] for i in ix])
    return x.to(device), y.to(device)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--vocab", type=Path, default=DEFAULT_VOCAB)
    parser.add_argument("--iters", type=int, default=3000)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--block-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=3e-3)
    parser.add_argument("--seed", type=int, default=1337)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    text = args.corpus.read_text(encoding="utf-8")
    tokenizer = CharTokenizer.from_text(text)
    data = torch.tensor(tokenizer.encode(text), dtype=torch.long)

    n = int(0.9 * len(data))
    train_data, val_data = data[:n], data[n:]

    config = MicroGPTConfig(vocab_size=tokenizer.vocab_size, block_size=args.block_size)
    model = MicroGPT(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)

    print(f"Dispositivo: {device} | vocabolario: {tokenizer.vocab_size} caratteri | dati: {len(data)} token")
    start = time.time()

    for step in range(1, args.iters + 1):
        xb, yb = get_batch(train_data, args.block_size, args.batch_size, device)
        _, loss = model(xb, yb)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        optimizer.step()

        if step % 200 == 0 or step == 1:
            model.eval()
            with torch.no_grad():
                xv, yv = get_batch(val_data, args.block_size, args.batch_size, device)
                _, val_loss = model(xv, yv)
            model.train()
            elapsed = time.time() - start
            print(f"step {step:5d}/{args.iters} | train loss {loss.item():.3f} | val loss {val_loss.item():.3f} | {elapsed:.1f}s")

    args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model_state": model.state_dict(), "config": config.__dict__}, args.checkpoint)
    tokenizer.save(args.vocab)
    print(f"Checkpoint salvato in {args.checkpoint}")
    print(f"Vocabolario salvato in {args.vocab}")


if __name__ == "__main__":
    main()
