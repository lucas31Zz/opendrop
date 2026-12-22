"""Remote access code + scoped session tokens.

The remote code lets a phone open the remote panel of the web app (live PC
info, per-monitor screenshots, uploads to selected folders) without the QR
code or the normal session code. It is generated automatically on the PC,
persisted in ``remote.json`` (separate from config.json, like session.json,
so ordinary settings saves never rewrite it) and rotated ONLY through the
desktop main-token route / Tauri command. Phone sessions unlocked with the
code get their own short-lived tokens that the regular OpenDrop routes
never accept, and rotation kills every one of them.
"""
import json
import os
import secrets
import threading
import time
from pathlib import Path

from opendrop.config.config import get_config_dir
from opendrop.security.tokens import generate_token

# Without O/0, I/1, L: readable by eye and easy to type on a phone.
REMOTE_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
REMOTE_CODE_LENGTH = 8
REMOTE_CODE_GROUP = 4
REMOTE_STATE_FILE = "remote.json"
DEFAULT_REMOTE_SESSION_TTL = 8 * 60 * 60


def generate_remote_code() -> str:
    return "".join(secrets.choice(REMOTE_CODE_ALPHABET)
                   for _ in range(REMOTE_CODE_LENGTH))


def format_remote_code(raw: str) -> str:
    """Display form: first group, dash, second group (e.g. ABCD-EFGH)."""
    if len(raw) <= REMOTE_CODE_GROUP:
        return raw
    return f"{raw[:REMOTE_CODE_GROUP]}-{raw[REMOTE_CODE_GROUP:]}"


def normalize_remote_code(value: object) -> str:
    """Uppercase ASCII letters/digits only: spaces and dashes are ignored.

    Validation does NOT silently drop characters outside the alphabet:
    input length must match the code length, otherwise a typo such as 0/O
    is rejected instead of accidentally matching a shorter string.
    """
    if not isinstance(value, str):
        return ""
    return "".join(c for c in value.upper() if c.isascii() and c.isalnum())


class RemoteAccess:
    def __init__(self, directory: str | Path | None = None,
                 session_ttl: int = DEFAULT_REMOTE_SESSION_TTL):
        self._dir = Path(directory) if directory is not None else get_config_dir()
        self._path = self._dir / REMOTE_STATE_FILE
        self._session_ttl = max(1, int(session_ttl))
        self._lock = threading.Lock()
        self._sessions: dict[str, tuple[float, str | None]] = {}
        self._code, self._rotated_at = self._load_or_create()

    @property
    def session_ttl(self) -> int:
        return self._session_ttl

    @property
    def code(self) -> str:
        with self._lock:
            return self._code

    @property
    def rotated_at(self) -> float:
        with self._lock:
            return self._rotated_at

    def _load_or_create(self) -> tuple[str, float]:
        try:
            with open(self._path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            raw = normalize_remote_code(data.get("code"))
            if len(raw) == REMOTE_CODE_LENGTH:
                try:
                    rotated_at = float(data.get("rotated_at") or 0)
                except (TypeError, ValueError):
                    rotated_at = 0.0
                return format_remote_code(raw), rotated_at
        except (OSError, json.JSONDecodeError, ValueError, TypeError):
            pass
        code = format_remote_code(generate_remote_code())
        rotated_at = time.time()
        self._persist(code, rotated_at)
        return code, rotated_at

    def _persist(self, code: str, rotated_at: float) -> None:
        tmp = self._path.with_suffix(".json.tmp")
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"code": code, "rotated_at": rotated_at}, f, indent=2)
            # The access code is a secret: keep the file private and leave
            # no temporary copy behind when the replace fails.
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
            os.replace(tmp, self._path)
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass
            # A read-only config folder must not crash the engine: the code
            # still lives in memory for this run.

    def validate_code(self, candidate: object) -> bool:
        normalized = normalize_remote_code(candidate)
        with self._lock:
            expected = normalize_remote_code(self._code)
        if len(expected) != REMOTE_CODE_LENGTH:
            return False
        if len(normalized) != len(expected):
            return False
        return secrets.compare_digest(normalized, expected)

    def rotate(self) -> str:
        code = format_remote_code(generate_remote_code())
        rotated_at = time.time()
        with self._lock:
            self._code = code
            self._rotated_at = rotated_at
            self._sessions.clear()
            self._persist(code, rotated_at)
        return code

    def _prune_locked(self, now: float) -> None:
        for token in [t for t, (deadline, _ip) in self._sessions.items()
                      if now >= deadline]:
            del self._sessions[token]

    def create_session(self, ip: str | None = None) -> str:
        token = generate_token()
        now = time.monotonic()
        with self._lock:
            self._prune_locked(now)
            self._sessions[token] = (now + self._session_ttl, ip)
        return token

    def validate_session(self, token: str | None) -> tuple[bool, str]:
        if not token:
            return (False, "missing")
        now = time.monotonic()
        with self._lock:
            rec = self._sessions.get(token)
            if rec is None:
                self._prune_locked(now)
                return (False, "invalid")
            if now >= rec[0]:
                del self._sessions[token]
                self._prune_locked(now)
                return (False, "expired")
            return (True, "ok")

    def invalidate_session(self, token: str) -> bool:
        with self._lock:
            return self._sessions.pop(token, None) is not None

    def invalidate_all(self) -> None:
        with self._lock:
            self._sessions.clear()

    def active_sessions(self) -> int:
        with self._lock:
            self._prune_locked(time.monotonic())
            return len(self._sessions)
