"""Where things live. App code and personal data are kept apart, so a new version of the
app never overwrites your data and the app folder never holds a secret."""
import os
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = APP_DIR / "web"
DOCS_DIR = APP_DIR / "docs"
REPO = "https://github.com/Jotaro1569/Control-Room/blob/main/docs/"


def home():
    override = os.environ.get("CONTROLROOM_HOME")
    if override:
        base = Path(override)
    elif os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ControlRoom"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "ControlRoom"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "control-room"
    base.mkdir(parents=True, exist_ok=True)
    return base


def sub(name):
    d = home() / name
    d.mkdir(parents=True, exist_ok=True)
    return d
