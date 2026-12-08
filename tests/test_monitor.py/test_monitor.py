"""Testes do SystemSampler — sem Qt, sem display, com psutil mockado."""
from types import SimpleNamespace

from araos.monitor import SystemSampler


def _fakes(cpu_values=(0.0, 42.0), times=(1000.0, 1000.0), net=((0, 0), (0, 0)),
           procs=()):
    cpu_iter = iter(cpu_values)
    time_iter = iter(times)
    net_iter = iter(net)

    def cpu_percent():
        try:
            return next(cpu_iter)
        except StopIteration:
            return 10.0

    def virtual_memory():
        return SimpleNamespace(percent=33.3, used=8 * 1024 * 1024)

    def disk_usage(_path):
        return SimpleNamespace(percent=55.5)

    def net_io_counters():
        try:
            sent, recv = next(net_iter)
        except StopIteration:
            sent, recv = 0, 0
        return SimpleNamespace(bytes_sent=sent, bytes_recv=recv)

    def process_iter(_attrs):
        return list(procs)

    return dict(
        cpu_percent=cpu_percent,
        virtual_memory=virtual_memory,
        disk_usage=disk_usage,
        net_io_counters=net_io_counters,
        process_iter=process_iter,
        boot_time=lambda: 0.0,
        time_fn=lambda: next(time_iter, 1000.0),
    )


def _proc(name, pid, cpu, rss_mb):
    return SimpleNamespace(info={
        "name": name, "pid": pid, "cpu_percent": cpu,
        "memory_info": SimpleNamespace(rss=int(rss_mb * 1024 * 1024)),
    })


def test_snapshot_has_keys_and_valid_ranges():
    sampler = SystemSampler(history=10)
    snap = sampler.snapshot()
    assert set(snap) == {
        "cpu_percent", "memory_percent", "memory_used_mb", "disk_percent",
        "net_sent_kbps", "net_recv_kbps", "uptime_s", "timestamp", "top_processes",
    }
    assert 0.0 <= snap["cpu_percent"] <= 100.0
    assert 0.0 <= snap["memory_percent"] <= 100.0
    assert 0.0 <= snap["disk_percent"] <= 100.0
    assert snap["memory_used_mb"] > 0
    assert snap["net_sent_kbps"] >= 0.0 and snap["net_recv_kbps"] >= 0.0
    assert snap["uptime_s"] >= 0.0
    assert isinstance(snap["top_processes"], list)


def test_history_respects_maxlen():
    sampler = SystemSampler(history=3, **_fakes(
        cpu_values=[0.0] + [10.0] * 6, times=[1000.0 + i for i in range(6)]))
    for _ in range(5):
        sampler.snapshot()
    assert len(sampler.history()) == 3


def test_net_rate_from_fake_counters():
    sampler = SystemSampler(history=10, **_fakes(
        cpu_values=[0.0, 10.0, 10.0],
        times=[1000.0, 1002.0],
        net=[(1000, 2000), (3048, 2000)],  # +2048 bytes enviados em 2s
    ))
    first = sampler.snapshot()
    assert first["net_sent_kbps"] == 0.0  # sem contadores anteriores
    second = sampler.snapshot()
    assert second["net_sent_kbps"] == 1.0  # 2048 B / 2 s / 1024
    assert second["net_recv_kbps"] == 0.0


def test_top_processes_sorted_by_cpu():
    procs = [_proc("baixo", 1, 5.0, 10), _proc("alto", 2, 90.0, 800),
             _proc("meio", 3, 40.0, 100)]
    sampler = SystemSampler(history=10, **_fakes(procs=procs))
    snap = sampler.snapshot()
    names = [p["name"] for p in snap["top_processes"]]
    assert names == ["alto", "meio", "baixo"]
    assert snap["top_processes"][0]["memory_mb"] == 800.0


def test_cpu_warmup_discards_first_call():
    # A primeira chamada de cpu_percent retorna 0.0; o __init__ a descarta.
    sampler = SystemSampler(history=10, **_fakes(cpu_values=[0.0, 42.0]))
    snap = sampler.snapshot()
    assert snap["cpu_percent"] == 42.0
