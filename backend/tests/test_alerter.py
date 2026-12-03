from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.models import (
    ContainerInfo,
    CpuMetrics,
    DockerMetrics,
    DockerSummary,
    HostMetrics,
    LoadAverage,
    MemoryMetrics,
    MetricsSnapshot,
    StorageMetrics,
    SwapMetrics,
)
from app.services.alerter import TelegramAlerter


def _make_settings(ignore: frozenset[str] = frozenset()) -> Settings:
    return Settings(
        server_name="hryalabs",
        admin_user="admin",
        admin_pass="secret",
        session_secret="test-secret",
        session_ttl_seconds=3600,
        cookie_secure=False,
        poll_interval_seconds=3.0,
        host_proc_path="/host/proc",
        host_sys_path="/host/sys",
        nas_mount_path="/mnt/nas",
        nas_host_label="/srv/nas",
        docker_base_url="unix:///var/run/docker.sock",
        telegram_bot_token="fake-token",
        telegram_chat_id="12345",
        alert_ram_threshold=90.0,
        alert_cooldown_seconds=300,
        alert_ignore_containers=ignore,
        static_dir=Path("."),
    )


def _make_snapshot(ram_percent: float, containers: list[tuple[str, str]] | None = None) -> MetricsSnapshot:
    items = [
        ContainerInfo(
            id=f"id-{idx}",
            name=name,
            image="nginx:alpine",
            status=status,
        )
        for idx, (name, status) in enumerate(containers or [])
    ]
    running = sum(1 for c in items if c.status == "running")
    return MetricsSnapshot(
        timestamp="2026-12-04T06:00:00Z",
        hostname="hryalabs",
        poll_interval_seconds=3.0,
        host=HostMetrics(
            cpu=CpuMetrics(
                percent=20.0,
                cores=2,
                temperature_c=48.0,
                temp_source="coretemp",
                load_avg=LoadAverage(**{"1m": 0.2, "5m": 0.2, "15m": 0.1}),
            ),
            memory=MemoryMetrics(
                total_bytes=4_000_000_000,
                used_bytes=int(4_000_000_000 * (ram_percent / 100.0)),
                available_bytes=int(4_000_000_000 * (1 - ram_percent / 100.0)),
                percent=ram_percent,
            ),
            swap=SwapMetrics(total_bytes=1_000_000_000, used_bytes=0, percent=0.0),
            uptime_seconds=3600,
        ),
        storage=StorageMetrics(
            mount_point="/mnt/nas",
            host_path="/srv/nas",
            mounted=True,
            total_bytes=1_000_000_000_000,
            used_bytes=200_000_000_000,
            free_bytes=800_000_000_000,
            percent=20.0,
        ),
        docker=DockerMetrics(
            available=True,
            summary=DockerSummary(total=len(items), running=running, stopped=len(items) - running),
            containers=items,
        ),
    )


def test_ram_alert_debounce_cooldown_and_hysteresis_recovery() -> None:
    sent: list[str] = []
    now = [1000.0]
    alerter = TelegramAlerter(_make_settings(), sender=sent.append, clock=lambda: now[0])

    # First two high readings should not alert yet (requires 3 consecutive).
    assert alerter.evaluate_sync(_make_snapshot(92.0)) == []
    assert alerter.evaluate_sync(_make_snapshot(93.0)) == []

    # Third consecutive reading triggers alert.
    msgs = alerter.evaluate_sync(_make_snapshot(94.0))
    assert len(msgs) == 1
    assert "High RAM usage" in msgs[0]

    # Within cooldown window: suppressed.
    now[0] += 60.0
    assert alerter.evaluate_sync(_make_snapshot(95.0)) == []

    # Above hysteresis band (87% > 90 - 5): still active, no recovery yet.
    assert alerter.evaluate_sync(_make_snapshot(87.0)) == []

    # Drops to 84%: sends recovery alert.
    recovery = alerter.evaluate_sync(_make_snapshot(84.0))
    assert len(recovery) == 1
    assert "recovered" in recovery[0].lower()
    assert len(sent) == 2


def test_container_exited_alert_ignore_and_recovery() -> None:
    sent: list[str] = []
    alerter = TelegramAlerter(
        _make_settings(ignore=frozenset({"oneshot-init"})),
        sender=sent.append,
    )

    # Ignored container does not trigger alerts.
    assert alerter.evaluate_sync(_make_snapshot(40.0, [("oneshot-init", "exited"), ("caddy", "running")])) == []

    # Real service stops: triggers once.
    down = alerter.evaluate_sync(_make_snapshot(40.0, [("oneshot-init", "exited"), ("caddy", "exited")]))
    assert len(down) == 1
    assert "caddy" in down[0]

    # Still down on next tick: does not spam.
    assert alerter.evaluate_sync(_make_snapshot(40.0, [("oneshot-init", "exited"), ("caddy", "exited")])) == []

    # Recovers: sends recovery notice.
    up = alerter.evaluate_sync(_make_snapshot(40.0, [("oneshot-init", "exited"), ("caddy", "running")]))
    assert len(up) == 1
    assert "recovered" in up[0].lower()
    assert "caddy" in up[0]
