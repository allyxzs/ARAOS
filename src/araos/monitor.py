"""Amostragem do sistema sem nenhuma dependência de interface gráfica.

O :class:`SystemSampler` encapsula o acesso ao ``psutil`` e devolve
dicionários simples, fáceis de serializar (JSON) e de testar. Todas as
fontes de dados podem ser injetadas por argumentos opcionais, o que
permite mockar o psutil nos testes sem tocar no sistema real.
"""
from __future__ import annotations

import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Iterable

import psutil


def _default_cpu_percent() -> float:
    return psutil.cpu_percent()


def _default_virtual_memory():
    return psutil.virtual_memory()


def _default_disk_usage(path: str):
    return psutil.disk_usage(path)


def _default_net_io_counters():
    return psutil.net_io_counters()


def _default_process_iter(attrs):
    return psutil.process_iter(attrs)


def _default_boot_time() -> float:
    return psutil.boot_time()


class SystemSampler:
    """Coleta snapshots periódicos do sistema e guarda um histórico curto."""

    def __init__(
        self,
        history: int = 60,
        *,
        cpu_percent: Callable[[], float] | None = None,
        virtual_memory: Callable[[], Any] | None = None,
        disk_usage: Callable[[str], Any] | None = None,
        net_io_counters: Callable[[], Any] | None = None,
        process_iter: Callable[[list], Iterable] | None = None,
        boot_time: Callable[[], float] | None = None,
        time_fn: Callable[[], float] | None = None,
    ) -> None:
        self._history: deque[dict] = deque(maxlen=history)
        self._cpu_percent = cpu_percent or _default_cpu_percent
        self._virtual_memory = virtual_memory or _default_virtual_memory
        self._disk_usage = disk_usage or _default_disk_usage
        self._net_io_counters = net_io_counters or _default_net_io_counters
        self._process_iter = process_iter or _default_process_iter
        self._boot_time = boot_time or _default_boot_time
        self._time = time_fn or time.time
        self._prev_net: tuple[int, int] | None = None
        self._prev_net_time: float | None = None
        # Aquecimento: a primeira chamada de psutil.cpu_percent() sempre
        # retorna 0.0; ela é descartada aqui para o primeiro snapshot
        # já trazer um valor real.
        self._cpu_percent()

    def snapshot(self) -> dict:
        """Coleta um snapshot do sistema e o registra no histórico."""
        now = self._time()
        cpu = self._cpu_percent()
        mem = self._virtual_memory()
        disk = self._disk_usage(str(Path.home()))
        net = self._net_io_counters()

        sent_kbps, recv_kbps = 0.0, 0.0
        if self._prev_net is not None and self._prev_net_time is not None:
            dt = now - self._prev_net_time
            if dt > 0:
                sent_kbps = (net.bytes_sent - self._prev_net[0]) / dt / 1024
                recv_kbps = (net.bytes_recv - self._prev_net[1]) / dt / 1024
        self._prev_net = (net.bytes_sent, net.bytes_recv)
        self._prev_net_time = now

        top = self._top_processes()

        snap = {
            "cpu_percent": round(max(0.0, min(100.0, float(cpu))), 2),
            "memory_percent": round(max(0.0, min(100.0, float(mem.percent))), 2),
            "memory_used_mb": round(float(mem.used) / 1024 / 1024, 2),
            "disk_percent": round(max(0.0, min(100.0, float(disk.percent))), 2),
            "net_sent_kbps": round(max(0.0, sent_kbps), 2),
            "net_recv_kbps": round(max(0.0, recv_kbps), 2),
            "uptime_s": round(max(0.0, now - self._boot_time()), 2),
            "timestamp": now,
            "top_processes": top,
        }
        self._history.append(snap)
        return snap

    def history(self) -> list[dict]:
        """Devolve uma cópia do histórico de snapshots (mais antigo primeiro)."""
        return list(self._history)

    def _top_processes(self, limit: int = 5) -> list[dict]:
        rows: list[dict] = []
        try:
            procs = self._process_iter(["name", "pid", "cpu_percent", "memory_info"])
        except Exception:
            return rows
        for proc in procs:
            info = getattr(proc, "info", {}) or {}
            name = info.get("name") or ""
            mem_info = info.get("memory_info")
            rss = getattr(mem_info, "rss", 0) or 0
            try:
                cpu = float(info.get("cpu_percent") or 0.0)
            except (TypeError, ValueError):
                cpu = 0.0
            rows.append(
                {
                    "name": name,
                    "pid": info.get("pid"),
                    "cpu_percent": round(cpu, 2),
                    "memory_mb": round(float(rss) / 1024 / 1024, 2),
                }
            )
        rows.sort(key=lambda row: row["cpu_percent"], reverse=True)
        return rows[:limit]
