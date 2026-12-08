"""Testes de CodeGenerator e AutoExecutor — sem Qt, sem display."""
import sys

import pytest

from araos.remediation import AutoExecutor, CodeGenerator


def test_templates_contain_parameters():
    gen = CodeGenerator()
    cpu = gen.generate("high_cpu", process="firefox", th=80)
    assert '"firefox"' in cpu and ">80" in cpu
    mem = gen.generate("high_memory", process="code", mb=500)
    assert '"code"' in mem and ">500" in mem
    temp = gen.generate("cleanup_temp", path="/tmp/xyz")
    assert "/tmp/xyz" in temp


def test_cleanup_recycle_raises_outside_windows():
    if sys.platform == "win32":
        pytest.skip("só faz sentido fora do Windows")
    with pytest.raises(RuntimeError, match="Windows"):
        CodeGenerator().generate("cleanup_recycle")


def test_executor_runs_harmless_script_and_audits(tmp_path):
    ex = AutoExecutor(tmp_path / "work")
    ok, out = ex.run('print("olá araos")', description="teste")
    assert ok is True
    assert "olá araos" in out
    entries = ex.audit_log()
    assert len(entries) == 1
    assert entries[0]["description"] == "teste"
    assert entries[0]["ok"] is True
    assert "olá araos" in entries[0]["output"]
    assert entries[0]["timestamp"]
    assert (tmp_path / "work" / "audit.jsonl").exists()


def test_executor_syntax_error_is_reported(tmp_path):
    ex = AutoExecutor(tmp_path / "work")
    ok, out = ex.run("def quebrado(", description="sintaxe")
    assert ok is False
    assert "SyntaxError" in out
    assert ex.audit_log()[0]["ok"] is False


def test_dry_run_does_not_execute(tmp_path):
    ex = AutoExecutor(tmp_path / "work")
    marker = tmp_path / "side-effect.txt"
    code = f"from pathlib import Path; Path({str(marker)!r}).write_text('x')"
    ok, out = ex.run(code, description="dry", dry_run=True)
    assert ok is True
    assert out.startswith("DRY-RUN")
    assert not marker.exists()
    assert ex.audit_log() == []


def test_executor_timeout(tmp_path):
    ex = AutoExecutor(tmp_path / "work")
    ok, out = ex.run("import time; time.sleep(60)", description="lento", timeout=1)
    assert ok is False
    assert "Timeout" in out
    assert ex.audit_log()[0]["ok"] is False


def test_audit_output_truncated_to_500_chars(tmp_path):
    ex = AutoExecutor(tmp_path / "work")
    ex.run('print("x" * 1000)', description="longo")
    assert len(ex.audit_log()[0]["output"]) <= 500
