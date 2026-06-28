import re
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from core.config import EVERNOTE_ACCESS_TOKEN
from core.evernote_client import EvernoteClient
from core.claude import classify_note, summarize_note

app = typer.Typer(name="enote", help="Evernote Assistant — note sorting and organization")
console = Console()


def _get_client() -> EvernoteClient:
    if not EVERNOTE_ACCESS_TOKEN:
        console.print("[red]No token found. Run 'enote auth' first.[/red]")
        raise typer.Exit(1)
    return EvernoteClient()


def _save_token(token: str):
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        content = env_path.read_text()
        if "EVERNOTE_ACCESS_TOKEN" in content:
            content = re.sub(
                r"EVERNOTE_ACCESS_TOKEN=.*",
                f"EVERNOTE_ACCESS_TOKEN={token}",
                content,
            )
        else:
            content += f"\nEVERNOTE_ACCESS_TOKEN={token}\n"
    else:
        content = f"EVERNOTE_ACCESS_TOKEN={token}\n"
    env_path.write_text(content)


def _strip_enml(content: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", content, flags=re.IGNORECASE)
    text = re.sub(r"</div>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</p>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<li[^>]*>", "• ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


@app.command()
def auth():
    """OAuth authentication with Evernote."""
    client = EvernoteClient(token="skip")
    token = client.authenticate()
    _save_token(token)
    console.print(f"[green]Token saved to .env[/green]")


@app.command()
def me():
    """Display Evernote account info."""
    client = _get_client()
    user = client.get_user()
    console.print(Panel(
        f"ID: {user['id']}\n"
        f"Username: {user['username']}\n"
        f"Email: {user['email']}\n"
        f"Name: {user['name']}",
        title="Evernote Account",
    ))


@app.command()
def notebooks():
    """List notebooks with note counts."""
    client = _get_client()
    nbs = client.list_notebooks(with_counts=True)
    table = Table(title="Notebooks")
    table.add_column("Name")
    table.add_column("Notes", justify="right")
    table.add_column("ID", style="dim")
    for nb in sorted(nbs, key=lambda x: x["name"]):
        table.add_row(nb["name"], str(nb["note_count"]), nb["id"])
    console.print(table)


@app.command()
def notes(
    notebook: str = typer.Option(None, "--notebook", "-n", help="Notebook ID"),
    limit: int = typer.Option(20, "--limit", "-l"),
):
    """List notes in a notebook."""
    client = _get_client()
    note_list = client.list_notes(notebook_id=notebook, limit=limit)
    table = Table(title=f"Notes ({len(note_list)})")
    table.add_column("Title")
    table.add_column("Tags")
    table.add_column("ID", style="dim")
    for n in note_list:
        tags = ", ".join(n["tags"]) if n["tags"] else ""
        table.add_row(n["title"], tags, n["id"])
    console.print(table)


@app.command()
def review(
    notebook: str = typer.Option(None, "--notebook", "-n", help="Notebook ID to review"),
    limit: int = typer.Option(50, "--limit", "-l"),
):
    """Note-by-note review — Tinder-style flow."""
    client = _get_client()
    note_list = client.list_notes(notebook_id=notebook, limit=limit)

    if not note_list:
        console.print("[yellow]No notes found.[/yellow]")
        raise typer.Exit()

    all_notebooks = client.list_notebooks()
    total = len(note_list)

    for i, note_meta in enumerate(note_list):
        note = client.get_note(note_meta["id"])
        plain_text = _strip_enml(note["content"])
        nb_name = next((nb["name"] for nb in all_notebooks if nb["id"] == note["notebook_id"]), "?")

        console.print()
        note_url = f"https://www.evernote.com/client/web#/notes/{note['id']}?n={note['id']}"
        console.print(Panel(
            f"[bold]{note['title']}[/bold]\n"
            f"Notebook: {nb_name}  |  Tags: {', '.join(note['tags']) or 'none'}\n"
            f"\n{plain_text[:500]}{'...' if len(plain_text) > 500 else ''}",
            title=f"Note {i + 1}/{total}",
            subtitle=f"[link={note_url}][dim]{note_url}[/dim][/link]",
            subtitle_align="right",
        ))

        console.print(
            "[bold cyan]k[/] eep  [bold cyan]o[/] bsolete  [bold cyan]c[/] lassify (Claude)  "
            "[bold cyan]s[/] ummarize (Claude)  [bold cyan]n[/] ext  [bold cyan]q[/] uit"
        )
        action = typer.prompt("Action", default="n")

        if action == "q":
            break
        elif action == "k":
            console.print("[green]Note kept.[/green]")
        elif action == "o":
            client.delete_note(note["id"])
            console.print("[red]Note sent to trash.[/red]")
        elif action == "c":
            console.print("[yellow]Analyzing with Claude...[/yellow]")
            suggestion = classify_note(note["title"], plain_text, all_notebooks)
            console.print(f"Suggestion: [bold]{suggestion}[/bold]")
            confirm = typer.confirm("Move note?", default=True)
            if confirm:
                target = next((nb for nb in all_notebooks if nb["name"] == suggestion), None)
                if target:
                    client.move_note(note["id"], target["id"])
                    console.print(f"[green]Note moved to {suggestion}[/green]")
                else:
                    console.print(f"[red]Notebook '{suggestion}' not found.[/red]")
        elif action == "s":
            console.print("[yellow]Summarizing with Claude...[/yellow]")
            summary = summarize_note(plain_text)
            console.print(Panel(summary, title="Summary"))
        elif action == "n":
            continue

    console.print("\n[bold]Review complete.[/bold]")


if __name__ == "__main__":
    app()
