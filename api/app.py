from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from core.evernote_client import EvernoteClient
from core.claude import classify_note, summarize_note

app = FastAPI(title="Evernote Assistant API")

_client: EvernoteClient | None = None
_review_index: dict[str, int] = {}


def get_client() -> EvernoteClient:
    global _client
    if _client is None:
        _client = EvernoteClient()
        if not _client.token:
            raise HTTPException(status_code=401, detail="No Evernote token configured")
    return _client


@app.get("/notebooks")
def list_notebooks():
    return get_client().list_notebooks()


@app.get("/notes")
def list_notes(notebook_id: str | None = None, offset: int = 0, limit: int = 20):
    return get_client().list_notes(notebook_id=notebook_id, offset=offset, limit=limit)


@app.get("/notes/{note_id}")
def get_note(note_id: str):
    return get_client().get_note(note_id)


@app.get("/review/next")
def review_next(notebook_id: str | None = None):
    client = get_client()
    key = notebook_id or "__all__"
    idx = _review_index.get(key, 0)
    notes = client.list_notes(notebook_id=notebook_id, offset=idx, limit=1)
    if not notes:
        return {"done": True}
    note = client.get_note(notes[0]["id"])
    _review_index[key] = idx + 1
    return {"done": False, "index": idx, "note": note}


class ReviewAction(BaseModel):
    action: str
    target_notebook_id: str | None = None
    tags: list[str] | None = None


@app.post("/review/{note_id}/action")
def review_action(note_id: str, body: ReviewAction):
    client = get_client()
    notebooks = client.list_notebooks()

    if body.action == "keep":
        return {"status": "kept"}

    elif body.action == "obsolete":
        client.delete_note(note_id)
        return {"status": "deleted"}

    elif body.action == "classify":
        note = client.get_note(note_id)
        import re
        plain = re.sub(r"<[^>]+>", "", note["content"])
        suggestion = classify_note(note["title"], plain, notebooks)
        target = next((nb for nb in notebooks if nb["name"] == suggestion), None)
        return {"status": "classified", "suggestion": suggestion, "target": target}

    elif body.action == "move":
        if not body.target_notebook_id:
            raise HTTPException(status_code=400, detail="target_notebook_id is required")
        client.move_note(note_id, body.target_notebook_id)
        return {"status": "moved"}

    elif body.action == "summarize":
        note = client.get_note(note_id)
        import re
        plain = re.sub(r"<[^>]+>", "", note["content"])
        summary = summarize_note(plain)
        return {"status": "summarized", "summary": summary}

    elif body.action == "tag":
        if not body.tags:
            raise HTTPException(status_code=400, detail="tags is required")
        client.tag_note(note_id, body.tags)
        return {"status": "tagged"}

    else:
        raise HTTPException(status_code=400, detail=f"Unknown action: {body.action}")
