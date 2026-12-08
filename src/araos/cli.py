"""Interface de linha de comando do ARAOS (sem Qt).

O núcleo — snapshot, doctor — roda headless, sem display e sem PyQt6.
A interface gráfica só é importada dentro de :func:`gui`, quando o
usuário pede explicitamente.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
from pathlib import Path

from araos import __version__
from araos.config import Settings
from araos.monitor import SystemSampler


def cmd_snapshot(settings: Settings, pretty: bool) -> int:
    """Imprime um snapshot do sistema em JSON."""
    sampler = SystemSampler(history=settings.history)
    snap = sampler.snapshot()
    print(json.dumps(snap, ensure_ascii=False, indent=2 if pretty else None))
    return 0


def cmd_doctor(settings: Settings) -> int:
    """Verifica o ambiente e imprime um relatório; sai 0 se o núcleo ok."""
    lines: list[str] = []
    ok = True

    py_version = platform.python_version_tuple()
    py_ok = (int(py_version[0]), int(py_version[1])) >= (3, 10)
    lines.append(
        f"[{'OK' if py_ok else 'FALHA'}] Python {platform.python_version()} "
        f"(requerido >= 3.10)"
    )
    ok = ok and py_ok

    try:
        import psutil

        lines.append(f"[OK] psutil {psutil.__version__} instalado")
    except ImportError:
        lines.append("[FALHA] psutil não instalado (pip install psutil)")
        ok = False

    lines.append(
        f"[OK] Plataforma: {platform.system()} {platform.release()} "
        f"({platform.machine()})"
    )

    try:
        import PyQt6  # noqa: F401

        lines.append("[OK] PyQt6 disponível — modo gráfico habilitado")
    except ImportError:
        lines.append("[AVISO] PyQt6 não instalado — modo gráfico indisponível")

    for label, path in (
        ("diretório de trabalho", settings.work_dir),
        ("diretório temporário", Path(tempfile.gettempdir())),
    ):
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".araos-write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            lines.append(f"[OK] {label} gravável: {path}")
        except OSError as exc:
            lines.append(f"[FALHA] {label} não gravável: {path} ({exc})")
            ok = False

    print(f"ARAOS doctor — versão {__version__}")
    print("\n".join(lines))
    print("Resultado: " + ("tudo certo" if ok else "há falhas a corrigir"))
    return 0 if ok else 1


def cmd_gui() -> int:
    """Abre a janela gráfica (importa o Qt só aqui)."""
    from araos.app import run_gui

    return run_gui()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="araos",
        description="ARAOS 1.0 — o computador que cuida de si mesmo.",
    )
    parser.add_argument("--version", action="version", version=f"ARAOS {__version__}")
    sub = parser.add_subparsers(dest="command")

    snap = sub.add_parser("snapshot", help="Imprime um snapshot do sistema em JSON")
    snap.add_argument("--pretty", action="store_true", help="JSON indentado")

    sub.add_parser("doctor", help="Verifica o ambiente e imprime um relatório")

    sub.add_parser("gui", help="Abre a janela gráfica (padrão sem subcomando)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada da CLI. Sem subcomando, abre a GUI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command == "snapshot":
        return cmd_snapshot(settings, pretty=args.pretty)
    if args.command == "doctor":
        return cmd_doctor(settings)
    return cmd_gui()


if __name__ == "__main__":
    sys.exit(main())
