"""Testes de Settings: padrões, variáveis de ambiente e JSON."""
import json

from araos.config import Settings


def test_defaults():
    s = Settings()
    assert s.cpu_threshold == 80.0
    assert s.mem_threshold_mb == 500
    assert s.temp_interval_s == 60
    assert s.recycle_interval_s == 300
    assert s.history == 60
    assert s.watched_processes == []
    assert s.work_dir.name == ".araos"


def test_env_override(monkeypatch):
    monkeypatch.setenv("ARAOS_CPU_THRESHOLD", "95.5")
    monkeypatch.setenv("ARAOS_MEM_THRESHOLD_MB", "1024")
    monkeypatch.setenv("ARAOS_TEMP_INTERVAL_S", "120")
    monkeypatch.setenv("ARAOS_RECYCLE_INTERVAL_S", "600")
    s = Settings.from_env()
    assert s.cpu_threshold == 95.5
    assert s.mem_threshold_mb == 1024
    assert s.temp_interval_s == 120
    assert s.recycle_interval_s == 600


def test_env_invalid_value_falls_back_to_default(monkeypatch):
    monkeypatch.setenv("ARAOS_CPU_THRESHOLD", "não-é-número")
    s = Settings.from_env()
    assert s.cpu_threshold == 80.0


def test_save_load_roundtrip(tmp_path):
    s = Settings(cpu_threshold=90.0, mem_threshold_mb=700,
                 watched_processes=["firefox", "code"])
    path = s.save(tmp_path / "settings.json")
    assert json.loads(path.read_text(encoding="utf-8"))["cpu_threshold"] == 90.0
    loaded = Settings.load(path)
    assert loaded.cpu_threshold == 90.0
    assert loaded.mem_threshold_mb == 700
    assert loaded.watched_processes == ["firefox", "code"]
    assert loaded.temp_interval_s == 60  # ausente no arquivo -> padrão
    assert str(loaded.work_dir) == str(s.work_dir)
