"""Testes da CLI — sem Qt, sem display (subprocesso para os comandos)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "araos.py"


def _run(*args, **kwargs):
    return subprocess.run(
        [sys.executable, str(LAUNCHER), *args],
        capture_output=True, text=True, cwd=ROOT, timeout=120, **kwargs,
    )


def test_cli_version_contains_1_0_0():
    result = _run("--version")
    assert result.returncode == 0
    assert "1.0.0" in result.stdout
    assert "ARAOS" in result.stdout


def test_cli_snapshot_returns_valid_json():
    result = _run("snapshot")
    assert result.returncode == 0
    snap = json.loads(result.stdout)
    for key in ("cpu_percent", "memory_percent", "memory_used_mb", "disk_percent",
                "net_sent_kbps", "net_recv_kbps", "uptime_s", "timestamp",
                "top_processes"):
        assert key in snap
    assert 0.0 <= snap["cpu_percent"] <= 100.0
    assert isinstance(snap["top_processes"], list)


def test_cli_snapshot_pretty_is_indented():
    result = _run("snapshot", "--pretty")
    assert result.returncode == 0
    assert "\n  " in result.stdout  # JSON indentado tem quebra + indentação


def test_cli_doctor_exits_zero():
    result = _run("doctor")
    assert result.returncode == 0
    assert "ARAOS doctor" in result.stdout
    assert "Python" in result.stdout
    assert "psutil" in result.stdout
    assert "Plataforma" in result.stdout


def test_cli_import_does_not_pull_pyqt6():
    # O núcleo headless não pode importar Qt, mesmo com o PyQt6 instalado.
    code = (
        "import sys; sys.path.insert(0, 'src'); "
        "import araos.cli; print('PyQt6' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, cwd=ROOT, timeout=60,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "False"
