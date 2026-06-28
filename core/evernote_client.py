import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import requests
from evernote.edam.notestore import NoteStore
from evernote.edam.userstore import UserStore
from evernote.edam.notestore.ttypes import NoteFilter, NotesMetadataResultSpec
from evernote.edam.type.ttypes import Note
from thrift.transport.THttpClient import THttpClient
from thrift.protocol.TBinaryProtocol import TBinaryProtocol

from core.config import (
    EVERNOTE_CONSUMER_KEY,
    EVERNOTE_CONSUMER_SECRET,
    EVERNOTE_ACCESS_TOKEN,
    EVERNOTE_SANDBOX,
)

CALLBACK_PORT = 10500
CALLBACK_URL = f"http://localhost:{CALLBACK_PORT}/callback"

SERVICE_HOST = "sandbox.evernote.com" if EVERNOTE_SANDBOX else "www.evernote.com"
USER_STORE_URL = f"https://{SERVICE_HOST}/edam/user"


def _get_user_store():
    transport = THttpClient(USER_STORE_URL)
    protocol = TBinaryProtocol(transport)
    return UserStore.Client(protocol)


class EvernoteClient:
    def __init__(self, token: str | None = None):
        self.token = token or EVERNOTE_ACCESS_TOKEN
        self._note_store_url: str | None = None
        if self.token and self.token != "skip":
            user_store = _get_user_store()
            self._note_store_url = user_store.getNoteStoreUrl(self.token)

    def _store(self) -> NoteStore.Client:
        """Return a fresh NoteStore client. THttpClient connections go stale across calls."""
        transport = THttpClient(self._note_store_url)
        transport.setCustomHeaders({"Authorization": f"Bearer {self.token}"})
        protocol = TBinaryProtocol(transport)
        return NoteStore.Client(protocol)

    def authenticate(self) -> str:
        base_url = f"https://{SERVICE_HOST}/oauth"

        response = requests.post(base_url, data={
            "oauth_consumer_key": EVERNOTE_CONSUMER_KEY,
            "oauth_signature": f"{EVERNOTE_CONSUMER_SECRET}&",
            "oauth_signature_method": "PLAINTEXT",
            "oauth_timestamp": str(int(__import__("time").time())),
            "oauth_nonce": str(__import__("random").randint(0, 999999)),
            "oauth_callback": CALLBACK_URL,
        })
        response.raise_for_status()
        params = parse_qs(response.text, keep_blank_values=True)
        oauth_token = params["oauth_token"][0]
        oauth_token_secret = params.get("oauth_token_secret", [""])[0]

        authorize_url = f"https://{SERVICE_HOST}/OAuth.action?oauth_token={oauth_token}"
        print("Opening browser for authorization...")
        webbrowser.open(authorize_url)

        oauth_verifier = self._wait_for_callback()

        response = requests.post(base_url, data={
            "oauth_consumer_key": EVERNOTE_CONSUMER_KEY,
            "oauth_signature": f"{EVERNOTE_CONSUMER_SECRET}&{oauth_token_secret}",
            "oauth_signature_method": "PLAINTEXT",
            "oauth_timestamp": str(int(__import__("time").time())),
            "oauth_nonce": str(__import__("random").randint(0, 999999)),
            "oauth_token": oauth_token,
            "oauth_verifier": oauth_verifier,
        })
        response.raise_for_status()
        params = parse_qs(response.text)
        access_token = params["oauth_token"][0]

        self.token = access_token
        user_store = _get_user_store()
        self._note_store_url = user_store.getNoteStoreUrl(access_token)
        return access_token

    def _wait_for_callback(self) -> str:
        result = {}

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                query = parse_qs(urlparse(self.path).query)
                if "oauth_verifier" in query:
                    result["oauth_verifier"] = query["oauth_verifier"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h1>Authorization successful. You can close this tab.</h1>")

            def log_message(self, format, *args):
                pass

        server = HTTPServer(("localhost", CALLBACK_PORT), CallbackHandler)
        server.handle_request()
        server.server_close()
        return result["oauth_verifier"]

    def get_user(self) -> dict:
        user_store = _get_user_store()
        user = user_store.getUser(self.token)
        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "name": user.name,
        }

    def list_notebooks(self, with_counts: bool = False) -> list[dict]:
        store = self._store()
        notebooks = store.listNotebooks(self.token)
        counts = {}
        if with_counts:
            count_filter = NoteFilter()
            result = self._store().findNoteCounts(self.token, count_filter, False)
            counts = result.notebookCounts or {}
        return [
            {
                "id": nb.guid,
                "name": nb.name,
                "note_count": counts.get(nb.guid, 0),
            }
            for nb in notebooks
        ]

    def list_notes(self, notebook_id: str | None = None, offset: int = 0, limit: int = 20) -> list[dict]:
        note_filter = NoteFilter()
        if notebook_id:
            note_filter.notebookGuid = notebook_id
        spec = NotesMetadataResultSpec(
            includeTitle=True,
            includeCreated=True,
            includeUpdated=True,
            includeNotebookGuid=True,
            includeTagGuids=True,
        )
        store = self._store()
        result = store.findNotesMetadata(self.token, note_filter, offset, limit, spec)
        tag_map = self._get_tag_map()
        notes = []
        for n in result.notes:
            tag_names = [tag_map.get(guid, guid) for guid in (n.tagGuids or [])]
            notes.append({
                "id": n.guid,
                "title": n.title,
                "notebook_id": n.notebookGuid,
                "tags": tag_names,
                "created": n.created,
                "updated": n.updated,
            })
        return notes

    def get_note(self, note_id: str) -> dict:
        store = self._store()
        note = store.getNote(self.token, note_id, True, False, False, False)
        tag_map = self._get_tag_map()
        tag_names = [tag_map.get(guid, guid) for guid in (note.tagGuids or [])]
        return {
            "id": note.guid,
            "title": note.title,
            "content": note.content,
            "notebook_id": note.notebookGuid,
            "tags": tag_names,
            "created": note.created,
            "updated": note.updated,
        }

    def move_note(self, note_id: str, notebook_id: str) -> None:
        note = Note(guid=note_id, notebookGuid=notebook_id)
        self._store().updateNote(self.token, note)

    def tag_note(self, note_id: str, tag_names: list[str]) -> None:
        store = self._store()
        existing_tags = {t.name: t.guid for t in store.listTags(self.token)}
        tag_guids = []
        for name in tag_names:
            if name in existing_tags:
                tag_guids.append(existing_tags[name])
            else:
                from evernote.edam.type.ttypes import Tag
                new_tag = self._store().createTag(self.token, Tag(name=name))
                tag_guids.append(new_tag.guid)
        note = Note(guid=note_id, tagGuids=tag_guids)
        self._store().updateNote(self.token, note)

    def delete_note(self, note_id: str) -> None:
        self._store().deleteNote(self.token, note_id)

    def update_note(self, note_id: str, title: str | None = None, content: str | None = None) -> None:
        store = self._store()
        note = store.getNote(self.token, note_id, True, False, False, False)
        if title:
            note.title = title
        if content:
            note.content = content
        self._store().updateNote(self.token, note)

    def _get_tag_map(self) -> dict[str, str]:
        tags = self._store().listTags(self.token)
        return {t.guid: t.name for t in tags}
