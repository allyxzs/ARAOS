"""Configuração do ARAOS: limites, intervalos e diretórios de trabalho.

Os valores podem vir de três fontes, nesta ordem de prioridade:
1. um arquivo JSON carregado com :meth:`Settings.load`;
2. variáveis de ambiente ``ARAOS_*`` lidas por :meth:`Settings.from_env`;
3. os padrões abaixo.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

ENV_VARS = {
    "cpu_threshold": ("ARAOS_CPU_THRESHOLD", float),
    "mem_threshold_mb": ("ARAOS_MEM_THRESHOLD_MB", float),
    "temp_interval_s": ("ARAOS_TEMP_INTERVAL_S", float),
    "recycle_interval_s": ("ARAOS_RECYCLE_INTERVAL_S", float),
}


@dataclass
class Settings:
    """Limites e intervalos do monitoramento e da auto-remediação."""

    cpu_threshold: float = 80.0
    mem_threshold_mb: float = 500.0
    temp_interval_s: float = 60.0
    recycle_interval_s: float = 300.0
    history: int = 60
    work_dir: Path = field(default_factory=lambda: Path.home() / ".araos")
    # Nomes de processos observados pelas regras de CPU/memória.
    # Vazio significa "qualquer processo".
    watched_processes: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "Settings":
        """Cria Settings aplicando overrides de variáveis ARAOS_*."""
        settings = cls()
        for attr, (env_name, cast) in ENV_VARS.items():
            raw = os.environ.get(env_name)
            if raw is None or raw == "":
                continue
            try:
                setattr(settings, attr, cast(raw))
            except (TypeError, ValueError):
                continue
        return settings

    @classmethod
    def load(cls, path: str | Path) -> "Settings":
        """Carrega Settings de um arquivo JSON (chaves ausentes usam o padrão)."""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        settings = cls()
        for key, value in data.items():
            if key == "work_dir":
                settings.work_dir = Path(value)
            elif key in cls.__dataclass_fields__:
                setattr(settings, key, value)
        return settings

    def save(self, path: str | Path) -> Path:
        """Grava as configurações em JSON e devolve o caminho usado."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        data["work_dir"] = str(self.work_dir)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
