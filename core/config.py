import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

EVERNOTE_CONSUMER_KEY = os.getenv("EVERNOTE_CONSUMER_KEY", "")
EVERNOTE_CONSUMER_SECRET = os.getenv("EVERNOTE_CONSUMER_SECRET", "")
EVERNOTE_ACCESS_TOKEN = os.getenv("EVERNOTE_ACCESS_TOKEN", "")
EVERNOTE_SANDBOX = os.getenv("EVERNOTE_SANDBOX", "false").lower() == "true"
