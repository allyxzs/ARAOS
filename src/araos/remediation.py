"""Geração e execução de scripts de auto-remediação.

Os quatro templates são os originais do ARAOS BETA 037, preservados
verbatim. A única mudança de comportamento é de segurança: o template
``cleanup_recycle`` depende do ``winshell`` e só existe no Windows —
gerá-lo em outra plataforma levanta :class:`RuntimeError`.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

# Templates originais do ARAOS BETA 037 (araos.py).
TEMPLATES = {
    "high_cpu": """
import psutil
for p in psutil.process_iter(['name','cpu_percent']):
    if p.info['name']=="{process}" and p.info['cpu_percent']>{th}:
        p.kill()
print("Killed high-CPU process")
""",
    "high_memory": """
import psutil
for p in psutil.process_iter(['name','memory_info']):
    if p.info['name']=="{process}" and p.info['memory_info'].rss/1024/1024>{mb}:
        p.kill()
print("Killed high-memory process")
""",
    "cleanup_temp": r"""
import shutil
from pathlib import Path
t = Path(r"{path}")
for f in t.iterdir():
    try:
        if f.is_file(): f.unlink()
        else: shutil.rmtree(f)
    except: pass
print("Temp folder cleaned")
""",
    "cleanup_recycle": """
import winshell
winshell.recycle_bin().empty(confirm=False, show_progress=False, sound=False)
print("Recycle bin emptied")
""",
}


class CodeGenerator:
    """Gera scripts de remediação a partir dos templates do ARAOS."""

    TEMPLATES = TEMPLATES

    def generate(self, kind: str, **ctx) -> str:
        if kind == "cleanup_recycle" and sys.platform != "win32":
            raise RuntimeError(
                "cleanup_recycle só está disponível no Windows (depende de winshell)"
            )
        tpl = self.TEMPLATES[kind]
        if "path" in ctx:
            ctx["path"] = Path(ctx["path"]).as_posix()
        return tpl.format(**ctx)


class AutoExecutor:
    """Executa scripts gerados com timeout e registro de auditoria."""

    def __init__(self, work_dir: str | Path):
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(exist_ok=True, parents=True)
        self.audit_path = self.work_dir / "audit.jsonl"

    def run(self, code: str, description: str = "", *, timeout: float = 30.0,
            dry_run: bool = False) -> tuple[bool, str]:
        """Executa ``code`` em um subprocesso e audita o resultado.

        Retorna ``(ok, output)``. Com ``dry_run=True`` nada é executado
        e o retorno é ``(True, "DRY-RUN: ...")``.
        """
        if dry_run:
            return True, f"DRY-RUN: {description or 'script'} não executado"
        try:
            compile(code, "<ara_auto>", "exec")
        except SyntaxError as exc:
            output = f"SyntaxError: {exc}"
            self._audit(description, False, output)
            return False, output
        with tempfile.NamedTemporaryFile(
            dir=self.work_dir, suffix=".py", delete=False,
            mode="w", encoding="utf-8",
        ) as tmp:
            tmp.write(code)
            path = tmp.name
        try:
            proc = subprocess.run(
                [sys.executable, path], capture_output=True, text=True, timeout=timeout
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            ok = proc.returncode == 0
        except subprocess.TimeoutExpired:
            output = f"Timeout após {timeout:g}s executando {description or 'script'}"
            ok = False
        self._audit(description, ok, output)
        return ok, output

    def audit_log(self) -> list[dict]:
        """Lê o registro de auditoria (uma entrada por linha JSON)."""
        if not self.audit_path.exists():
            return []
        entries: list[dict] = []
        for line in self.audit_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return entries

    def _audit(self, description: str, ok: bool, output: str) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "description": description,
            "ok": ok,
            "output": output[:500],
        }
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
