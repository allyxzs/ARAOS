"""Testes das regras de remediação — sem Qt, sem display."""
import sys

from araos.config import Settings
from araos.rules import evaluate_rules


def _snapshot(procs, timestamp=1000.0):
    return {"timestamp": timestamp, "top_processes": procs}


def _proc(name, cpu=0.0, mem_mb=0.0):
    return {"name": name, "pid": 1, "cpu_percent": cpu, "memory_mb": mem_mb}


def test_cpu_rule_fires_above_threshold_only():
    settings = Settings(cpu_threshold=80.0, temp_interval_s=10**9,
                        recycle_interval_s=10**9)
    fired = evaluate_rules(_snapshot([_proc("firefox", cpu=95.0)]), settings, {})
    assert len(fired) == 1
    assert fired[0].kind == "high_cpu"
    assert "firefox" in fired[0].description
    assert "firefox" in fired[0].code and ">80" in fired[0].code

    quiet = evaluate_rules(_snapshot([_proc("firefox", cpu=50.0)]), settings, {})
    assert quiet == []


def test_cpu_rule_is_not_hardcoded_to_chrome():
    # O BETA 037 só olhava chrome.exe; a 1.0 observa qualquer processo.
    settings = Settings(cpu_threshold=80.0, temp_interval_s=10**9,
                        recycle_interval_s=10**9)
    fired = evaluate_rules(_snapshot([_proc("firefox", cpu=99.0)]), settings, {})
    assert [a.kind for a in fired] == ["high_cpu"]


def test_cpu_rule_respects_watched_processes():
    settings = Settings(cpu_threshold=80.0, watched_processes=["code"],
                        temp_interval_s=10**9, recycle_interval_s=10**9)
    snap = _snapshot([_proc("firefox", cpu=95.0), _proc("code", cpu=95.0)])
    fired = evaluate_rules(snap, settings, {})
    assert len(fired) == 1
    assert "code" in fired[0].description


def test_memory_rule_fires_above_threshold_only():
    settings = Settings(mem_threshold_mb=500, temp_interval_s=10**9,
                        recycle_interval_s=10**9)
    fired = evaluate_rules(_snapshot([_proc("code", mem_mb=900.0)]), settings, {})
    assert len(fired) == 1
    assert fired[0].kind == "high_memory"
    assert ">500" in fired[0].code

    quiet = evaluate_rules(_snapshot([_proc("code", mem_mb=100.0)]), settings, {})
    assert quiet == []


def test_temp_rule_respects_interval_and_updates_state():
    settings = Settings(temp_interval_s=60, recycle_interval_s=10**9)
    state = {}
    first = evaluate_rules(_snapshot([], timestamp=1000.0), settings, state)
    assert [a.kind for a in first] == ["cleanup_temp"]
    assert state["last_temp"] == 1000.0

    # Dentro do intervalo: não dispara de novo.
    second = evaluate_rules(_snapshot([], timestamp=1030.0), settings, state)
    assert second == []

    # Após o intervalo: dispara e atualiza o estado.
    third = evaluate_rules(_snapshot([], timestamp=1061.0), settings, state)
    assert [a.kind for a in third] == ["cleanup_temp"]
    assert state["last_temp"] == 1061.0


def test_recycle_rule_respects_interval_and_updates_state():
    settings = Settings(temp_interval_s=10**9, recycle_interval_s=300)
    state = {}
    first = evaluate_rules(_snapshot([], timestamp=1000.0), settings, state)
    assert [a.kind for a in first] == ["cleanup_recycle"]
    assert state["last_recycle"] == 1000.0
    second = evaluate_rules(_snapshot([], timestamp=1100.0), settings, state)
    assert second == []
    third = evaluate_rules(_snapshot([], timestamp=1301.0), settings, state)
    assert [a.kind for a in third] == ["cleanup_recycle"]


def test_recycle_outside_windows_has_empty_code():
    settings = Settings(temp_interval_s=10**9, recycle_interval_s=300)
    action = evaluate_rules(_snapshot([], timestamp=1000.0), settings, {})[0]
    if sys.platform == "win32":
        assert "winshell" in action.code
    else:
        assert action.kind == "cleanup_recycle"
        assert action.code == ""  # o worker descarta fora do Windows


def test_recycle_on_windows_generates_code(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    settings = Settings(temp_interval_s=10**9, recycle_interval_s=300)
    action = evaluate_rules(_snapshot([], timestamp=1000.0), settings, {})[0]
    assert action.kind == "cleanup_recycle"
    assert "winshell" in action.code
