"""Chat da terminale con il motore di AI locale.

Uso:
    python -m local_ai.cli
"""

from __future__ import annotations

from local_ai.engine import get_engine


def main() -> None:
    print("Planet-Earth — AI locale (digita 'exit' per uscire)\n")
    engine = get_engine()
    print(f"Motore attivo: {engine.describe()}\n")

    while True:
        try:
            prompt = input("Tu> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if prompt.lower() in {"exit", "quit"}:
            break
        if not prompt:
            continue

        output = engine.generate(prompt, max_new_tokens=200)
        print(f"AI> {output}\n")


if __name__ == "__main__":
    main()
