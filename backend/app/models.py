from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class LoadAverage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    m1: float = Field(alias="1m")
    m5: float = Field(alias="5m")
    m15: float = Field(alias="15m")


class CpuMetrics(BaseModel):
    percent: float
    cores: int
    temperature_c: float | None = None
    temp_source: str | None = None
    load_avg: LoadAverage


class MemoryMetrics(BaseModel):
    total_bytes: int
    used_bytes: int
    available_bytes: int
    percent: float


class SwapMetrics(BaseModel):
    total_bytes: int
    used_bytes: int
    percent: float


class NetworkMetrics(BaseModel):
    interface: str | None = None
    rx_bytes_per_sec: float = 0.0
    tx_bytes_per_sec: float = 0.0
    rx_total_bytes: int = 0
    tx_total_bytes: int = 0


class ProcessInfo(BaseModel):
    pid: int
    name: str
    memory_bytes: int
    memory_percent: float


class HostMetrics(BaseModel):
    cpu: CpuMetrics
    memory: MemoryMetrics
    swap: SwapMetrics
    uptime_seconds: int
    network: NetworkMetrics | None = None
    top_processes: list[ProcessInfo] = Field(default_factory=list)


class RootfsMetrics(BaseModel):
    mount_point: str = "/"
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float


class DriveTemperature(BaseModel):
    label: str
    temperature_c: float


class StorageMetrics(BaseModel):
    mount_point: str
    host_path: str
    mounted: bool
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float
    error: str | None = None
    rootfs: RootfsMetrics | None = None
    drive_temps: list[DriveTemperature] = Field(default_factory=list)


class ContainerInfo(BaseModel):
    id: str
    name: str
    display_name: str | None = None
    project_name: str | None = None
    image: str
    status: str
    health: str | None = None
    restart_count: int = 0
    memory_bytes: int | None = None
    memory_limit_bytes: int | None = None
    uptime_seconds: int | None = None
    started_at: str | None = None


class ContainerLogsResponse(BaseModel):
    id: str
    name: str
    display_name: str
    tail: int
    lines: list[str]


class DockerSummary(BaseModel):
    total: int
    running: int
    stopped: int


class DockerMetrics(BaseModel):
    available: bool
    error: str | None = None
    summary: DockerSummary
    containers: list[ContainerInfo]


class HistoryPoint(BaseModel):
    timestamp: str
    cpu_percent: float
    memory_percent: float


class MetricsSnapshot(BaseModel):
    timestamp: str
    hostname: str
    poll_interval_seconds: float
    host: HostMetrics
    storage: StorageMetrics
    docker: DockerMetrics
    history: list[HistoryPoint] = Field(default_factory=list)


class LoginRequest(BaseModel):
    username: str
    password: str


class AuthUserResponse(BaseModel):
    authenticated: bool
    username: str


class HealthResponse(BaseModel):
    status: str
    server_name: str
