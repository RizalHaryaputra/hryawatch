from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from app.collectors.docker_stats import (
    DockerCollector,
    compute_memory_bytes,
    derive_display_name,
    parse_docker_timestamp,
)
from app.collectors.host import (
    read_cpu_temperature,
    read_host_uptime,
    read_load_average,
    read_proc_net_dev,
    read_top_processes,
)
from app.collectors.storage import StorageCollector, is_path_mounted, read_drive_temperatures


def test_read_cpu_temperature_prefers_coretemp_hwmon(tmp_path: Path) -> None:
    hwmon0 = tmp_path / "class" / "hwmon" / "hwmon0"
    hwmon1 = tmp_path / "class" / "hwmon" / "hwmon1"
    hwmon0.mkdir(parents=True)
    hwmon1.mkdir(parents=True)

    (hwmon0 / "name").write_text("acpitz\n")
    (hwmon0 / "temp1_input").write_text("41000\n")

    (hwmon1 / "name").write_text("coretemp\n")
    (hwmon1 / "temp1_input").write_text("52500\n")
    (hwmon1 / "temp2_input").write_text("55200\n")

    temp_c, source = read_cpu_temperature(str(tmp_path))
    assert temp_c == 55.2
    assert source == "coretemp"


def test_read_cpu_temperature_falls_back_to_thermal_zone(tmp_path: Path) -> None:
    zone = tmp_path / "class" / "thermal" / "thermal_zone0"
    zone.mkdir(parents=True)
    (zone / "type").write_text("x86_pkg_temp\n")
    (zone / "temp").write_text("47800\n")

    temp_c, source = read_cpu_temperature(str(tmp_path))
    assert temp_c == 47.8
    assert source == "x86_pkg_temp"


def test_read_host_uptime_and_loadavg(tmp_path: Path) -> None:
    (tmp_path / "uptime").write_text("123456.78 234567.89\n")
    (tmp_path / "loadavg").write_text("0.45 0.31 0.22 1/180 4321\n")

    assert read_host_uptime(str(tmp_path)) == 123456
    load = read_load_average(str(tmp_path))
    assert load.m1 == 0.45
    assert load.m5 == 0.31
    assert load.m15 == 0.22


def test_storage_collector_handles_missing_mount(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    collector = StorageCollector(str(missing), "/srv/nas")
    result = collector.collect()
    assert result.mounted is False
    assert result.total_bytes == 0
    assert result.error is not None


def test_storage_collector_reads_existing_directory(tmp_path: Path) -> None:
    collector = StorageCollector(str(tmp_path), "/srv/nas")
    result = collector.collect()
    assert result.total_bytes > 0
    assert 0.0 <= result.percent <= 100.0


def test_compute_memory_bytes_cgroup_v2_and_v1() -> None:
    v2_stats = {
        "memory_stats": {
            "usage": 100_000_000,
            "limit": 500_000_000,
            "stats": {"inactive_file": 25_000_000},
        }
    }
    used, limit = compute_memory_bytes(v2_stats)
    assert used == 75_000_000
    assert limit == 500_000_000

    v1_stats = {
        "memory_stats": {
            "usage": 80_000_000,
            "limit": 256_000_000,
            "stats": {"cache": 10_000_000},
        }
    }
    used_v1, limit_v1 = compute_memory_bytes(v1_stats)
    assert used_v1 == 70_000_000
    assert limit_v1 == 256_000_000


def test_parse_docker_timestamp() -> None:
    dt = parse_docker_timestamp("2026-12-03T10:15:30.123456789Z")
    assert dt is not None
    assert dt.year == 2026
    assert parse_docker_timestamp("0001-01-01T00:00:00Z") is None


def test_is_path_mounted_returns_false_for_missing(tmp_path: Path) -> None:
    assert is_path_mounted(str(tmp_path / "missing")) is False


def test_docker_collector_collects_and_sorts_containers() -> None:
    running = MagicMock()
    running.id = "111111111111"
    running.short_id = "1111111111"
    running.name = "traefik"
    running.status = "running"
    running.attrs = {
        "Config": {"Image": "traefik:v3.1"},
        "State": {"StartedAt": "2026-12-03T10:00:00.000000000Z"},
    }
    running.stats.return_value = {
        "memory_stats": {
            "usage": 64_000_000,
            "limit": 4_000_000_000,
            "stats": {"inactive_file": 4_000_000},
        }
    }

    exited = MagicMock()
    exited.id = "222222222222"
    exited.short_id = "2222222222"
    exited.name = "backup-job"
    exited.status = "exited"
    exited.attrs = {
        "Config": {"Image": "alpine:3.20"},
        "State": {"StartedAt": "2026-12-02T00:00:00Z"},
    }

    fake_client = MagicMock()
    fake_client.containers.list.return_value = [exited, running]

    collector = DockerCollector("unix:///var/run/docker.sock")
    collector._client = fake_client
    try:
        result = collector.collect()
    finally:
        collector.close()

    assert result.available is True
    assert result.summary.total == 2
    assert result.summary.running == 1
    assert result.summary.stopped == 1
    assert result.containers[0].name == "traefik"
    assert result.containers[0].memory_bytes == 60_000_000
    assert result.containers[1].name == "backup-job"
    assert result.containers[1].memory_bytes is None


def test_read_proc_net_dev_filters_virtual_interfaces(tmp_path: Path) -> None:
    net_dir = tmp_path / "net"
    net_dir.mkdir(parents=True)
    (net_dir / "dev").write_text(
        "Inter-|   Receive                                                |  Transmit\n"
        " face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n"
        "    lo: 100000 100 0 0 0 0 0 0 100000 100 0 0 0 0 0 0\n"
        "docker0: 50000 50 0 0 0 0 0 0 25000 25 0 0 0 0 0 0\n"
        "veth12ab: 40000 40 0 0 0 0 0 0 20000 20 0 0 0 0 0 0\n"
        "enp2s0: 9876543 1200 0 0 0 0 0 0 1234567 900 0 0 0 0 0 0\n"
    )

    counters = read_proc_net_dev(str(tmp_path))
    assert list(counters.keys()) == ["enp2s0"]
    assert counters["enp2s0"] == (9876543, 1234567)


def test_read_drive_temperatures_reads_drivetemp_and_nvme(tmp_path: Path) -> None:
    hwmon0 = tmp_path / "class" / "hwmon" / "hwmon0"
    hwmon1 = tmp_path / "class" / "hwmon" / "hwmon1"
    (hwmon0 / "device").mkdir(parents=True)
    (hwmon1 / "device").mkdir(parents=True)

    (hwmon0 / "name").write_text("coretemp\n")
    (hwmon0 / "temp1_input").write_text("48000\n")

    (hwmon1 / "name").write_text("drivetemp\n")
    (hwmon1 / "device" / "model").write_text("ST1000LM048\n")
    (hwmon1 / "temp1_input").write_text("36000\n")

    temps = read_drive_temperatures(str(tmp_path))
    assert len(temps) == 1
    assert temps[0].label == "ST1000LM048"
    assert temps[0].temperature_c == 36.0


def test_read_top_processes_returns_sorted_subset() -> None:
    procs = read_top_processes(limit=5)
    assert 1 <= len(procs) <= 5
    assert all(p.memory_bytes > 0 for p in procs)
    assert procs == sorted(procs, key=lambda p: p.memory_bytes, reverse=True)


def test_derive_display_name_strips_coolify_suffix_and_uses_labels() -> None:
    name1, proj1 = derive_display_name("hryawatch-uo4sxdyxqgzxqpvzes2ex7vy-20261204T115652")
    assert name1 == "hryawatch"
    assert proj1 is None

    name2, proj2 = derive_display_name(
        "rjyp12g7dtlxvr60nhbr9pdc-20261128T080911",
        {"coolify.applicationName": "omnigallery:main-rjyp12g7dtlxvr60nhbr9pdc", "coolify.projectName": "Web App"},
    )
    assert name2 == "omnigallery"
    assert proj2 == "Web App"


def test_docker_collector_extracts_health_and_restart_count() -> None:
    running = MagicMock()
    running.id = "333333333333"
    running.short_id = "3333333333"
    running.name = "hryawatch-uo4sxdyxqgzxqpvzes2ex7vy-20261204T115652"
    running.status = "running"
    running.attrs = {
        "RestartCount": 2,
        "Config": {"Image": "hryawatch:latest", "Labels": {"coolify.projectName": "Monitoring"}},
        "State": {"StartedAt": "2026-12-04T10:00:00Z", "Health": {"Status": "healthy"}},
    }
    running.stats.return_value = {"memory_stats": {"usage": 50_000_000, "limit": 128_000_000}}
    running.logs.return_value = b"2026-12-04T10:00:01Z INFO started\n2026-12-04T10:00:02Z INFO ready\n"

    fake_client = MagicMock()
    fake_client.containers.list.return_value = [running]
    fake_client.containers.get.return_value = running

    collector = DockerCollector("unix:///var/run/docker.sock")
    collector._client = fake_client
    try:
        metrics = collector.collect()
        logs = collector.get_container_logs("3333333333", tail=100)
    finally:
        collector.close()

    c = metrics.containers[0]
    assert c.display_name == "hryawatch"
    assert c.project_name == "Monitoring"
    assert c.health == "healthy"
    assert c.restart_count == 2
    assert logs.lines == ["2026-12-04T10:00:01Z INFO started", "2026-12-04T10:00:02Z INFO ready"]
