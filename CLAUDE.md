# Evernote Assistant

## Project

Personal tool for sorting and organizing Evernote notes. Main flow: note-by-note review ("Tinder") with Claude assistance for classification and summarization.

## Stack

- Python 3.11, pip + venv
- CLI: typer + rich
- API: FastAPI + uvicorn
- Evernote: `evernote3` SDK (Thrift types only — do NOT use `evernote.api.client` which imports `oauth2`, incompatible with Python 3.11+)
- OAuth 1.0a: implemented manually with `requests`
- Claude: subprocess call to `claude -p` (uses Pro subscription, not the paid API)

## Structure

```
core/config.py            — loads .env (dotenv)
core/evernote_client.py   — Evernote API wrapper (auth + CRUD)
core/claude.py            — claude -p calls (classify, summarize)
cli/app.py                — typer CLI (auth, me, notebooks, notes, review)
api/app.py                — FastAPI REST API (REST endpoints)
notes/                    — learning notes (not code, not versioned)
```

## Commands

```bash
source venv/bin/activate
python -m cli.app --help          # CLI
uvicorn api.app:app --reload      # API (docs: localhost:8000/docs)
```

## Evernote API Constraints

- **Strict rate limit**: errorCode 19, cooldown ~1h. Never loop API calls per item. Use batch calls (e.g. `findNoteCounts` without filter for all notebooks at once).
- **Personal token**: can create/read/update notes, notebooks, tags. Cannot delete notebooks/tags, access all account info, or permanently delete notes.
- **Token expires after 1 year.** Consumer key: `personal-5642`. Evernote no longer issues new API keys.
- **All NoteStore/UserStore calls** require `self.token` as the first argument.
- Do NOT import `from evernote.api.client import EvernoteClient` — it triggers the `oauth2` import which crashes on Python 3.11+.

## Current State

- OAuth auth works (token saved to .env)
- `me` command works
- `notebooks`, `notes`, `review` commands: implemented, not yet tested (rate limit hit on first test)
- FastAPI REST API: implemented, not yet tested
- Claude integration (classify, summarize): implemented, not yet tested
