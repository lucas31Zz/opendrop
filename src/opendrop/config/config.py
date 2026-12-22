import json
import os
from pathlib import Path

from opendrop.themes import DEFAULT_THEME


def get_config_dir() -> Path:
    appdata = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OpenDrop"
    return Path.home() / ".opendrop"


def get_default_download_dir() -> Path:
    downloads = Path.home() / "Downloads" / "OpenDrop"
    downloads.mkdir(parents=True, exist_ok=True)
    return downloads


def get_default_share_dir() -> Path:
    share = Path.home() / "Downloads" / "OpenDrop" / "Partage"
    share.mkdir(parents=True, exist_ok=True)
    return share


CONFIG_FILE = "config.json"


def load_config(directory: str | Path | None = None) -> dict:
    # `directory` lets the server read/write the config of its own config
    # dir (temp dir in tests); None keeps the production behavior.
    config_dir = Path(directory) if directory is not None else get_config_dir()
    config_path = config_dir / CONFIG_FILE
    defaults = {
        "download_directory": str(get_default_download_dir()),
        "share_directory": str(get_default_share_dir()),
        "preferred_port": 8080,
        "session_expires_in": 3600,
        "trust_proxy": False,
        # UI language: "en" (default) or "fr".
        "language": "en",
        # Desktop UI theme: one id from opendrop.themes.THEMES (default
        # "dark"). Also published on /api/info so the phone page can
        # follow it.
        "theme": DEFAULT_THEME,
        # Remote phone upload targets. Empty/missing = the receive folder
        # is the single implicit destination. A send targets at most 10.
        "remote_destinations": [],
    }
    if config_path.exists():
        try:
            # utf-8-sig: tolerate a BOM, otherwise the whole file would be
            # skipped silently and the user's folders would be lost.
            with open(config_path, "r", encoding="utf-8-sig") as f:
                saved = json.load(f)
            defaults.update(saved)
        except (json.JSONDecodeError, OSError):
            pass
    # A settings save before the first engine boot can persist empty
    # folder fields (the window had nothing to prefill them with). An
    # empty path can never be created or served, so fall back to the
    # default folders instead of crashing at startup.
    for key, getter in (("download_directory", get_default_download_dir),
                        ("share_directory", get_default_share_dir)):
        value = defaults.get(key)
        text = value.strip() if isinstance(value, str) else ""
        defaults[key] = text if text else str(getter())
    return defaults


def save_config(config: dict, directory: str | Path | None = None) -> None:
    # Same `directory` contract as load_config: None = production dir.
    config_dir = Path(directory) if directory is not None else get_config_dir()
    config_dir.mkdir(parents=True, exist_ok=True)
    config_path = config_dir / CONFIG_FILE
    # Atomic replace: an interrupted write must not corrupt the settings
    # file (which would silently reset the receive/share folders).
    tmp = config_path.with_name(config_path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
        os.replace(tmp, config_path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
