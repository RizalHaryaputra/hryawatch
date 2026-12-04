# hryawatch

Lightweight, single-container self-hosted monitoring dashboard built for the `hryalabs` home server (Intel Celeron N3350, 4 GB RAM, Ubuntu Server, `/srv/nas`, Coolify).

## Features

- **Host hardware telemetry (read-only):** reads host CPU usage, CPU temperature directly from `/host/sys` (`coretemp`, `x86_pkg_temp`, `acpitz`), RAM and Swap usage, 1m/5m/15m load average, and host uptime from `/host/proc`.
- **NAS storage monitoring:** tracks free, used, and total capacity on `/mnt/nas` (bind-mounted read-only from host `/srv/nas`) and checks mount health via `/proc/self/mountinfo`.
- **Docker container overview:** queries `/var/run/docker.sock` using `one_shot=True` inside a small thread pool to report container status, memory consumption, and uptime without blocking CPU cycles.
- **Real-time updates:** single centralized 3-second poller pushing snapshots over Server-Sent Events (`/api/stream`) with `/api/metrics` JSON fallback.
- **Access control and optional alerting:** protected by HMAC-signed `HttpOnly` session cookies (`ADMIN_USER` / `ADMIN_PASS`) plus HTTP Basic Auth fallback, with optional Telegram alerts for sustained RAM > 90% or stopped containers.

## Project Structure

```text
hryawatch/
├── backend/
│   ├── app/
│   │   ├── collectors/       # host.py, storage.py, docker_stats.py
│   │   ├── routers/          # auth.py, metrics.py
│   │   ├── services/         # poller.py, alerter.py
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── models.py
│   │   └── state.py
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   └── src/
│       ├── components/
│       ├── composables/
│       └── utils/
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

## Deploy on Coolify

1. Create a new **Docker Compose** resource in Coolify pointing to `https://github.com/RizalHaryaputra/hryawatch` (`main` branch).
2. Set the required environment variables in Coolify:
   - `ADMIN_USER` (default: `admin`)
   - `ADMIN_PASS` (required)
   - `SESSION_SECRET` (recommended: random 32-byte hex string so sessions persist across container restarts)
   - `COOKIE_SECURE=true` (when served behind Coolify HTTPS; set `false` for plain HTTP on LAN)
3. Optionally configure Telegram alerts:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `ALERT_RAM_THRESHOLD=90`
   - `ALERT_COOLDOWN_SECONDS=300`
   - `ALERT_IGNORE_CONTAINERS=` (comma-separated container names to ignore when exited)
4. Assign your domain to service `hryawatch` on port `8000` and deploy.

## API Endpoints

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Container healthcheck (`{"status": "ok", "server_name": "hryalabs"}`) |
| `POST` | `/api/auth/login` | Public | Validates credentials and sets `hryawatch_session` cookie |
| `POST` | `/api/auth/logout` | Required | Clears session cookie |
| `GET` | `/api/auth/me` | Required | Returns authenticated operator username |
| `GET` | `/api/metrics` | Required | Returns latest telemetry snapshot JSON (cookie or HTTP Basic Auth) |
| `GET` | `/api/stream` | Required | Server-Sent Events stream (`event: metrics`, `X-Accel-Buffering: no`) |

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate   # or: source .venv/bin/activate
pip install -r requirements-dev.txt
ADMIN_USER=admin ADMIN_PASS=admin uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```bash
PYTHONPATH=backend pytest backend/tests -v
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.
