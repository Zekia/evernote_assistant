import subprocess
import json


def ask_claude(prompt: str) -> str:
    result = subprocess.run(
        ["claude", "-p", prompt],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Claude error: {result.stderr}")
    return result.stdout.strip()


def classify_note(title: str, content: str, notebooks: list[dict]) -> str:
    notebook_names = [nb["name"] for nb in notebooks]
    prompt = (
        f"You are an Evernote note sorting assistant. "
        f"Available notebooks: {json.dumps(notebook_names)}\n\n"
        f"Note title: {title}\n"
        f"Content (excerpt): {content[:1000]}\n\n"
        f"Which notebook should this note go into? "
        f"Reply with only the exact notebook name, nothing else."
    )
    return ask_claude(prompt)


def summarize_note(content: str) -> str:
    prompt = (
        f"Summarize this Evernote note in 2-3 concise sentences. "
        f"Content:\n{content[:3000]}"
    )
    return ask_claude(prompt)
