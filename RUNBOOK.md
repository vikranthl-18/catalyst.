# Catalyst Preview — Run Doc

Catalyst = FastAPI backend (`backend/`) + Next.js frontend (`frontend/`).
The browser app (port 3000) reads live signals from the backend API (port 8000).

## Reproduce the artifacts a fresh checkout needs

Env files are copied from the main checkout (never symlink):

```
cp <main_checkout>/frontend/.env.local   frontend/.env.local
cp <main_checkout>/backend/.env          backend/.env
```

Install dependencies:

```
# Frontend (npm; see frontend/package-lock.json)
cd frontend && npm install   # node_modules

# Backend (root venv at ./venv)
cd ..                         # from frontend -> project root
venv/bin/python -m pip install -r backend/requirements.txt
```

> IMPORTANT — pydantic pin (broken in this venv): the venv is Python 3.7 with an
> unpinned `requirements.txt`. It resolved pydantic **v2**, which FastAPI 0.103.2
> cannot use and which **hangs** on Python 3.7 (uvicorn never binds; empty logs).
> The backend will NOT start until pydantic is downgraded to v1:
>
> ```
> venv/bin/python -m pip install "pydantic>=1.10,<2"
> ```
>
> After pinning, verify startup timing: backend imports take ~5s; uvicorn reaches
> "Application startup complete" shortly after. Do not trust a <6s timeout.

## Run the servers detached

The terminal tool tears down background children on script exit, so a process must
be detached into its own session. Use the included double-fork daemonizer (POSIX
`os.setsid` — macOS has no `setsid` binary) at `scripts/daemonize.py`:

Backend (port 8000):

```
# from project root
venv/bin/python scripts/daemonize.py --pidfile /tmp/catalyst_backend.pid -- \
  sh -c 'exec venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 \
  >> <checkout>/.freebuff/preview-<id>.log 2>&1'
```

Wait ~15s (slow startup), then confirm: `curl -s http://127.0.0.1:8000/` returns the
TradeSentinel API JSON. Capture the real PID via `pgrep -f "uvicorn backend.main"`.

Frontend (port 3000):

```
cd frontend && \
  ../venv/bin/python ../scripts/daemonize.py --pidfile /tmp/catalyst_frontend.pid -- \
  sh -c 'exec node <checkout>/frontend/node_modules/.bin/next dev -p 3000 \
  >> <checkout>/.freebuff/preview-<id>.log 2>&1'
```

Wait for Turbopack to be ready; port binds *before* "Ready in" is printed, so probe
`curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3000/` — first hit triggers a
~10-20s cold compile. The listening node PID is found via `lsof -nP -iTCP:3000`.

## Preview registration

- URL: `http://127.0.0.1:3000/dashboard` (loopback)
- PID: the node process listening on :3000

## Notes

- The dashboard calls `GET http://localhost:8000/news`; backend CORS is wide open
  (`allow_origins=["*"]`, non-credentialed fetch) so no proxy is required.
- `/analyze` for a ticker re-fetches live news and re-scores; it can take many
  seconds and its aggregate score can differ from the stored `/news` signal.