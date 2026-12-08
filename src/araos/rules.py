"""Regras de auto-remediação: do snapshot às ações propostas.

As regras são funções puras sobre o snapshot e as configurações — não
tocam no sistema e não dependem de Qt, o que permite testá-las sem
display. O ``state`` é um dicionário mutável (``last_temp`` /
``last_recycle``) que a função atualiza quando uma regra de limpeza
dispara, para respeitar os intervalos configurados.
"""
from __future__ import annotations

import sys
import tempfile
from dataclasses import dataclass

from araos.config import Settings
from araos.remediation import CodeGenerator


@dataclass
class Action:
    """Uma remediação proposta, aguardando confirmação do usuário."""

    description: str
    kind: str
    code: str


def evaluate_rules(
    snapshot: dict,
    settings: Settings,
    state: dict,
    generator: CodeGenerator | None = None,
) -> list[Action]:
    """Avalia as regras sobre um snapshot e devolve as ações propostas."""
    gen = generator or CodeGenerator()
    actions: list[Action] = []
    now = float(snapshot.get("timestamp", 0) or 0)
    watched = set(settings.watched_processes or [])

    def watched_ok(name: str) -> bool:
        return not watched or name in watched

    # CPU alto: qualquer processo acima do limiar (o BETA 037 só olhava
    # chrome.exe — esse escopo fixo era um bug e foi removido).
    for proc in snapshot.get("top_processes", []):
        name = proc.get("name") or ""
        cpu = float(proc.get("cpu_percent") or 0.0)
        if name and watched_ok(name) and cpu > settings.cpu_threshold:
            code = gen.generate("high_cpu", process=name, th=settings.cpu_threshold)
            actions.append(
                Action(f"Kill {name} (CPU>{settings.cpu_threshold:g}%)", "high_cpu", code)
            )

    # Memória alta: qualquer processo com RSS acima do limiar.
    for proc in snapshot.get("top_processes", []):
        name = proc.get("name") or ""
        mem_mb = float(proc.get("memory_mb") or 0.0)
        if name and watched_ok(name) and mem_mb > settings.mem_threshold_mb:
            code = gen.generate(
                "high_memory", process=name, mb=settings.mem_threshold_mb
            )
            actions.append(
                Action(
                    f"Kill {name} (Mem>{settings.mem_threshold_mb:g}MB)",
                    "high_memory",
                    code,
                )
            )

    # Limpeza da pasta temporária, respeitando o intervalo configurado.
    if now - float(state.get("last_temp", 0) or 0) > settings.temp_interval_s:
        code = gen.generate("cleanup_temp", path=tempfile.gettempdir())
        actions.append(Action("Cleanup Temp Folder", "cleanup_temp", code))
        state["last_temp"] = now

    # Lixeira: só existe no Windows. Fora dele a ação é proposta com o
    # código vazio e o worker a descarta — o filtro vive no worker.
    if now - float(state.get("last_recycle", 0) or 0) > settings.recycle_interval_s:
        code = (
            gen.generate("cleanup_recycle") if sys.platform == "win32" else ""
        )
        actions.append(Action("Empty Recycle Bin", "cleanup_recycle", code))
        state["last_recycle"] = now

    return actions
