# Catalyst — AI-Driven Stock & Options Signal Terminal

An analytical interface that brings complex analysis and reasoning to the investing community, using real-world news to deliver reliable financial advice to everyday people. Built for day traders who have other things to do — or are just getting started.

Catalyst ingests live financial news, scores each headline with AI (Gemini + TextBlob fallback), anchors the numbers to real technicals, and produces concrete **target entry / exit / stop-loss** advice per ticker — for both **Options (volatility)** and **Stock (long-term dip-buying)** strategies.

## What it does

- **News Context** — headlines are pre-categorized (Earnings, Executive Changes, Analyst Upgrades…) and weighted; a "priced in" check dampens reactions when a stock has already moved.
- **Beta Filter** — watches the SPY; when the market is bearish (>1.5% down), bullish scores are penalized to avoid catching falling knives.
- **Technical Anchors** — every target is grounded in current price, support/resistance, SMA50/SMA200, RSI, and 48-hour high/low — no hallucinated targets.
- **Self-Learning Loop** — past performance, top mistakes (case studies), and score-accuracy stats are fed back into the scoring so the model improves over time.
- **Continuity Context** — previous analyses for the same ticker keep advice consistent unless the trend fundamentally changed.
- **User Strategy & Timeframe** — per-user choices between Options (volatility) and Long-Term (dip-buying) alerts, across 1-day / 1-week / 1-month horizons.
- **Alerts** — email (Brevo) and SMS (Twilio) notifications for triggered signals.

## Architecture

```
backend/   FastAPI + APScheduler + SQLAlchemy — news scraping, AI scoring,
           signal generation, paper-trading hooks, notifications
frontend/  Next.js (React 19, Tailwind v4) — the trading-terminal UI
```

The browser app (port 3000) reads live signals from the FastAPI backend (port 8000).

## Quickstart

### 1. Backend

```bash
# Python 3.7+ venv (or system python)
python -m venv venv
venv/bin/python -m pip install -r backend/requirements.txt
venv/bin/python -m pip install "pydantic>=1.10,<2"   # required: see RUNBOOK

cp backend/.env.example backend/.env    # then fill in your keys
venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env.local   # then fill in your keys
npm run dev                  # http://localhost:3000/dashboard
```

Full operational details (detached servers, pydantic pin rationale, port probes) are in [RUNBOOK.md](RUNBOOK.md).

## Repository layout

```
backend/           FastAPI app — analyzer, scraper, scheduler, learning, notifications, execution
frontend/          Next.js app — dashboard terminal, watchlist, deep-dive analysis panel
scripts/           helper tooling (daemonizer for detached servers)
RUNBOOK.md         how to reproduce and run the full stack
```

## Environment variables

Copy the examples and fill in real values — never commit `.env` files:

- `frontend/.env.example` → `frontend/.env.local` (NextAuth secret, Google OAuth)
- `backend/.env.example` → `backend/.env` (Gemini, Twilio, Brevo, Alpaca)

## Deployment notes

- The backend serves the API on port 8000; CORS is wide open (`allow_origins=["*"]`, non-credentialed fetch).
- `GET /news` returns the current scored signal feed; `POST /analyze` re-fetches live news for a ticker and re-scores it on demand.
- The pydantic pin matters: an unpinned `requirements.txt` can resolve pydantic v2, which hangs uvicorn on Python 3.7.
