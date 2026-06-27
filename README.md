# Evernote Assistant

Personal tool for sorting and organizing Evernote notes, with Claude assistance (via Claude Code CLI).

Two entry points: a **CLI** for direct terminal use, and a **REST API** (FastAPI) designed as a backend for a future mobile web app (PWA).

## Architecture

```
core/                  Shared business logic
  config.py            Configuration (.env)
  evernote_client.py   Evernote API wrapper (OAuth 1.0a + Thrift)
  claude.py            Claude Code CLI calls (claude -p)
cli/
  app.py               Typer CLI
api/
  app.py               FastAPI REST API
```

## Installation

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

## Evernote Authentication

Run the OAuth flow (opens the browser):

```bash
python -m cli.app auth
```

The access token is saved automatically to `.env`. It expires after 1 year.

Verify the connection:

```bash
python -m cli.app me
```

## CLI

```bash
python -m cli.app --help
```

| Command     | Description                                       |
|-------------|---------------------------------------------------|
| `auth`      | OAuth authentication with Evernote                |
| `me`        | Display account info                              |
| `notebooks` | List notebooks with note counts                   |
| `notes`     | List notes (options: `--notebook`, `--limit`)     |
| `review`    | Note-by-note review (Tinder-style flow)           |

### Review flow

```bash
python -m cli.app review
python -m cli.app review --notebook NOTEBOOK_ID --limit 30
```

Available actions for each note:

- **k** (keep) : do nothing, move to next
- **o** (obsolete) : send note to trash
- **c** (classify) : Claude suggests a notebook, you confirm the move
- **s** (summarize) : Claude generates a summary of the note
- **n** (next) : skip without action
- **q** (quit) : stop the review

## REST API

```bash
uvicorn api.app:app --reload
```

Interactive documentation: http://localhost:8000/docs

### Endpoints

| Method | Route                       | Description                                          |
|--------|-----------------------------|------------------------------------------------------|
| GET    | `/notebooks`                | List notebooks                                       |
| GET    | `/notes`                    | List notes (query: `notebook_id`, `offset`, `limit`) |
| GET    | `/notes/{note_id}`          | Note detail                                          |
| GET    | `/review/next`              | Next note to review (query: `notebook_id`)           |
| POST   | `/review/{note_id}/action`  | Apply an action to a note                            |

### Actions (POST /review/{note_id}/action)

JSON body:

```json
{"action": "keep"}
{"action": "obsolete"}
{"action": "classify"}
{"action": "move", "target_notebook_id": "..."}
{"action": "summarize"}
{"action": "tag", "tags": ["tag1", "tag2"]}
```

## Claude Integration

Classification and summarization features use [Claude Code](https://docs.anthropic.com/en/docs/claude-code) in non-interactive mode (`claude -p`). This uses your existing Claude Pro subscription, not the paid token API.

Prerequisite: have Claude Code installed and authenticated (`claude` available in PATH).

## Technical Notes

- **Evernote API**: based on Apache Thrift, not REST. OAuth 1.0a auth is implemented manually with `requests` (the `evernote3` SDK is used only for Thrift types and NoteStore/UserStore calls).
- **Rate limiting**: the Evernote API enforces a strict rate limit (~1h cooldown). Avoid per-item looping API calls.
- **"Personal" token**: cannot delete notebooks/tags or access all account info. Notes can be trashed but not permanently deleted.

## Links

- [Evernote API Documentation](https://dev.evernote.com/doc/)
- [Evernote OAuth](https://dev.evernote.com/doc/articles/authentication.php)
- [Token Permissions](https://dev.evernote.com/doc/articles/permissions.php)
- [Expired Token Handling](https://dev.evernote.com/doc/articles/revoked_expired_auth.php)
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code)
