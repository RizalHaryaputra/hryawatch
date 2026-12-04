from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_float(value: str | None, default: float, minimum: float = 0.0) -> float:
    if not value:
        return default
    try:
        parsed = float(value)
        return max(minimum, parsed)
    except ValueError:
        return default


def _parse_int(value: str | None, default: int, minimum: int = 0) -> int:
    if not value:
        return default
    try:
        parsed = int(value)
        return max(minimum, parsed)
    except ValueError:
        return default


def _parse_csv_set(value: str | None) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(item.strip() for item in value.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    server_name: str
    admin_user: str
    admin_pass: str
    session_secret: str
    session_ttl_seconds: int
    cookie_secure: bool
    poll_interval_seconds: float
    host_proc_path: str
    host_sys_path: str
    nas_mount_path: str
    nas_host_label: str
    docker_base_url: str
    telegram_bot_token: str
    telegram_chat_id: str
    alert_ram_threshold: float = 90.0
    alert_cpu_temp_threshold: float = 80.0
    alert_nas_threshold: float = 85.0
    alert_cooldown_seconds: int = 300
    alert_ignore_containers: frozenset[str] = frozenset()
    alert_daily_digest_enabled: bool = True
    alert_daily_digest_hour: int = 8
    alert_tz_offset_hours: int = 7
    static_dir: Path = Path("static")

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)


def load_settings() -> Settings:
    default_static = Path(__file__).resolve().parent.parent / "static"
    static_env = os.getenv("STATIC_DIR")

    return Settings(
        server_name=os.getenv("SERVER_NAME", "hryalabs").strip() or "hryalabs",
        admin_user=os.getenv("ADMIN_USER", "admin"),
        admin_pass=os.getenv("ADMIN_PASS", "admin"),
        session_secret=os.getenv("SESSION_SECRET") or secrets.token_hex(32),
        session_ttl_seconds=_parse_int(os.getenv("SESSION_TTL_SECONDS"), 60 * 60 * 24 * 7, minimum=300),
        cookie_secure=_parse_bool(os.getenv("COOKIE_SECURE"), default=False),
        poll_interval_seconds=_parse_float(os.getenv("POLL_INTERVAL_SECONDS"), 3.0, minimum=1.0),
        host_proc_path=os.getenv("HOST_PROC_PATH", "/host/proc"),
        host_sys_path=os.getenv("HOST_SYS_PATH", "/host/sys"),
        nas_mount_path=os.getenv("NAS_MOUNT_PATH", "/mnt/nas"),
        nas_host_label=os.getenv("NAS_HOST_LABEL", "/srv/nas"),
        docker_base_url=os.getenv("DOCKER_BASE_URL", "unix:///var/run/docker.sock"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        alert_ram_threshold=_parse_float(os.getenv("ALERT_RAM_THRESHOLD"), 90.0, minimum=1.0),
        alert_cpu_temp_threshold=_parse_float(os.getenv("ALERT_CPU_TEMP_THRESHOLD"), 80.0, minimum=30.0),
        alert_nas_threshold=_parse_float(os.getenv("ALERT_NAS_THRESHOLD"), 85.0, minimum=1.0),
        alert_cooldown_seconds=_parse_int(os.getenv("ALERT_COOLDOWN_SECONDS"), 300, minimum=30),
        alert_ignore_containers=_parse_csv_set(os.getenv("ALERT_IGNORE_CONTAINERS")),
        alert_daily_digest_enabled=_parse_bool(os.getenv("ALERT_DAILY_DIGEST_ENABLED"), default=True),
        alert_daily_digest_hour=min(23, _parse_int(os.getenv("ALERT_DAILY_DIGEST_HOUR"), 8, minimum=0)),
        alert_tz_offset_hours=max(-12, min(14, int(os.getenv("ALERT_TZ_OFFSET_HOURS", "7") or "7"))),
        static_dir=Path(static_env) if static_env else default_static,
    )
