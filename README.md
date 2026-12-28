# Hercule

Hercule aims to investigate operational questions across business systems. Stage 1 establishes the API, contracts, SQLite setup and frontend shell. See [architecture](docs/architecture.md) for the planned engine.

## Local setup

Use Python 3.13 and Node 22.17 or compatible versions. Run these PowerShell commands from the repository root. Copy .env.example to .env if you want overrides. Process environment variables take precedence. Keep provider credentials in the root .env and leave them blank for Stage 1. Never put secrets in frontend variables or NEXT_PUBLIC_*.

### API

```powershell
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m app.db.database
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m app.main
```

[Health](http://127.0.0.1:8000/health) reports process readiness. The default SQLite path is relative to backend. The explicit database command creates the file. No provider account is required.

### Web (second terminal)

```powershell
cd frontend
npm ci
npm run dev
```

Open [Hercule](http://localhost:3000). Run npm run lint, npm run typecheck and npm run build in frontend for verification. Use npm start after building to serve the production build locally.

## Atlas Stage 4

See the [investigation API and evaluation guide](docs/stage-4.md) for SQLite history, resumable event streams and paired Gemini evaluations.
