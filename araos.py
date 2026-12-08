#!/usr/bin/env python3
"""Launcher fino do ARAOS.

Insere ``src/`` no ``sys.path`` para que ``python araos.py`` funcione
sem instalar o pacote, e delega tudo para ``araos.cli:main``.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from araos.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
