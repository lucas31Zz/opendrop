"""Paired-device registry: pairing token + known devices.

The registry remembers which devices (phones/tablets) have already been
paired with this instance, so the web UI can recognise them on later
visits ("Share info with this device" opt-in, remember-device label).

The token lets a device prove it was paired before; the records survive
server restarts. A Disconnect (dissociate) leaves an identity tombstone
(ip + device id) behind so the pairing token that browser still stores
can never heal itself back into the registry - only an explicit re-pair
or a token reset clears it. Like the session state, the file is only
rewritten when something actually changes: reading the registry never
creates it.
"""
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from opendrop.config.config import get_config_dir
from opendrop.security.fileutil import atomic_write_text
from opendrop.security.tokens import generate_token

DEVICE_FILE = "devices.json"
# Bounds on the persisted registry: a paired client sends the device token
# on every request, and behind a trusted proxy each distinct X-Forwarded-For
# used to add another record. The registry now stays bounded both in entry
# count and in field size.
MAX_DEVICES = 64
MAX_REVOKED = 256
MAX_UA_LEN = 256
MAX_DID_LEN = 128


def _clean_ua(value: object) -> str:
    return str(value or "")[:MAX_UA_LEN]


def _clean_did(value: object) -> str:
    return str(value or "")[:MAX_DID_LEN]


def parse_user_agent(ua: str) -> dict:
    """Best-effort {"device", "browser", "os"} breakdown of a User-Agent.

    Unknown parts are empty strings. Simple ordered keyword scan: Edge
    must be matched before Chrome (and both before Safari) because every
    Chromium/WebKit UA embeds the previous names.
    """
    ua = ua or ""

    device = ""
    if "iPhone" in ua:
        device = "iPhone"
    elif "iPad" in ua:
        device = "iPad"

    # iOS UAs also contain "Mac OS X": test them first.
    os_name = ""
    if "Windows" in ua:
        os_name = "Windows"
    elif "Android" in ua:
        os_name = "Android"
    elif "iPhone OS" in ua or "iPad OS" in ua or "CPU OS" in ua:
        os_name = "iOS"
    elif "Mac OS X" in ua:
        os_name = "macOS"
    elif "Linux" in ua:
        os_name = "Linux"

    browser = ""
    for keyword, name in (("Edg", "Edge"), ("Chrome", "Chrome"),
                          ("Firefox", "Firefox"), ("Safari", "Safari")):
        if keyword in ua:
            browser = name
            break

    return {"device": device, "browser": browser, "os": os_name}


class DeviceRegistry:
    """Persistent registry of paired devices, keyed by IP.

    The HTTP server is threaded: every operation holds one lock around
    its read-modify-write section.
    """

    def __init__(self, directory: str | Path | None = None):
        base = Path(directory) if directory else get_config_dir()
        self._path = base / DEVICE_FILE
        self._lock = threading.Lock()
        self._token: str | None = None
        self._devices: dict[str, dict] = {}
        # Identity tombstones of dissociated devices: [{"ip", "did"}].
        # A tombstone outranks the device-token heal in _check_token.
        self._revoked: list[dict] = []
        self._load()

    # --- persistence ----------------------------------------------------

    def _load(self) -> None:
        """Fill state from disk; missing/corrupt file → fresh empty state."""
        try:
            with open(self._path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return
        if not isinstance(data, dict):
            return
        token = data.get("device_token")
        if isinstance(token, str) and token:
            self._token = token
        devices = data.get("devices")
        if isinstance(devices, dict):
            items = [(ip, rec) for ip, rec in devices.items()
                     if isinstance(ip, str) and isinstance(rec, dict)]
            # Keep the newest MAX_DEVICES records from an oversized file.
            for ip, rec in items[-MAX_DEVICES:]:
                self._devices[ip[:64]] = {
                    "ua": _clean_ua(rec.get("ua", "")),
                    "did": _clean_did(rec.get("did", "")),
                    "share_info": bool(rec.get("share_info", False)),
                    "added_at": rec.get("added_at", ""),
                }
        revoked = data.get("revoked")
        if isinstance(revoked, list):
            # Older files have no tombstones at all; a malformed entry
            # is dropped, never a reason to refuse the whole file.
            self._revoked = [
                {"ip": str(r.get("ip"))[:64], "did": _clean_did(r.get("did", ""))}
                for r in revoked
                if isinstance(r, dict) and r.get("ip")
            ][-MAX_REVOKED:]

    def save(self) -> None:
        """Write state to disk (utf-8, indent 2), atomically."""
        with self._lock:
            self._save_locked()

    def _save_locked(self) -> None:
        if not self._token:
            self._token = generate_token()
        # The pairing token is a secret, like session.json's token: write
        # through an exclusive, unpredictable temp file already in 0600.
        try:
            atomic_write_text(
                self._path,
                json.dumps({"device_token": self._token,
                            "devices": self._devices,
                            "revoked": self._revoked}, indent=2),
                mode=0o600,
            )
        except OSError:
            pass

    # --- token ----------------------------------------------------------

    @property
    def token(self) -> str:
        """Pairing token: 32 alnum chars, persisted only on first mutation."""
        with self._lock:
            if not self._token:
                self._token = generate_token()
            return self._token

    def rotate(self) -> str:
        """Generate a new token, persist it, and return it.

        A reset is the amnesty: with the pairing token rotated, the old
        tombstones can no longer block anyone (their token is dead
        anyway), so they go too instead of piling up in the file.
        """
        with self._lock:
            self._token = generate_token()
            self._revoked = []
            self._save_locked()
            return self._token

    # --- devices --------------------------------------------------------

    @staticmethod
    def _copy(ip: str, rec: dict) -> dict:
        return {"ip": ip,
                "ua": rec.get("ua", ""),
                "did": rec.get("did", ""),
                "share_info": bool(rec.get("share_info", False)),
                "added_at": rec.get("added_at", "")}

    def is_registered(self, ip: str) -> bool:
        with self._lock:
            return ip in self._devices

    def get(self, ip: str) -> dict | None:
        """Copy of the record {ua, did, share_info, added_at}, or None."""
        with self._lock:
            rec = self._devices.get(ip)
            if rec is None:
                return None
            copy = self._copy(ip, rec)
            copy.pop("ip")
            return copy

    def list_devices(self) -> list[dict]:
        """Copies of every record, sorted by added_at."""
        with self._lock:
            out = [self._copy(ip, rec) for ip, rec in self._devices.items()]
        out.sort(key=lambda d: d["added_at"])
        return out

    def register(self, ip: str, ua: str = "", did: str = "",
                 share_info: bool | None = None) -> bool:
        """Add or update the record for `ip`, then persist only if changed.

        A record holding the same non-empty `did` at another IP is
        removed first (a device keeps its identity when its IP changes).
        On update, `share_info=None` keeps the existing value; a new
        record gets False. `added_at` is set on create and kept on update.

        Returns False (without mutating anything) when a NEW device would
        exceed MAX_DEVICES: an existing paired device is never silently
        evicted by a registration. Freeing a slot (Disconnect or Reset)
        or moving a known `did` (which removes its old record first) still
        works at capacity.
        """
        ua = _clean_ua(ua)
        did = _clean_did(did)
        with self._lock:
            changed = False
            if did:
                for other in list(self._devices):
                    if other != ip and self._devices[other].get("did") == did:
                        del self._devices[other]
                        changed = True
            rec = self._devices.get(ip)
            if rec is None:
                if len(self._devices) >= MAX_DEVICES:
                    # Do not evict a paired device to make room: the
                    # desktop must Disconnect/Reset one first. The caller
                    # turns False into a refusal before clearing tombstones.
                    return False
                self._devices[ip] = {
                    "ua": ua,
                    "did": did,
                    "share_info": False if share_info is None else bool(share_info),
                    "added_at": datetime.now(timezone.utc).isoformat(),
                }
                changed = True
            else:
                if rec.get("ua") != ua:
                    rec["ua"] = ua
                    changed = True
                if rec.get("did") != did:
                    rec["did"] = did
                    changed = True
                if share_info is not None:
                    wanted = bool(share_info)
                    if bool(rec.get("share_info", False)) != wanted:
                        rec["share_info"] = wanted
                        changed = True
            # Unchanged device-token requests (the common case: every
            # authenticated request re-proves the token) must not rewrite
            # devices.json on disk.
            if changed:
                self._save_locked()
            return True

    def set_share_info(self, ip: str, value: bool) -> bool:
        """Persist the user's share-info opt-in for `ip`.

        Returns False (without saving) if the device is not registered.
        """
        with self._lock:
            rec = self._devices.get(ip)
            if rec is None:
                return False
            value = bool(value)
            if bool(rec.get("share_info", False)) != value:
                rec["share_info"] = value
                self._save_locked()
            return True

    def remove(self, ip: str) -> bool:
        """Forget the device at `ip`; True if it existed."""
        with self._lock:
            if ip not in self._devices:
                return False
            del self._devices[ip]
            self._save_locked()
            return True

    def known_did(self, did: str) -> bool:
        """True when a registered device already owns this non-empty did."""
        did = _clean_did(did)
        if not did:
            return False
        with self._lock:
            return any(rec.get("did") == did
                       for rec in self._devices.values())

    def is_pristine(self) -> bool:
        """True when no device was ever paired and no tombstone exists."""
        with self._lock:
            return not self._devices and not self._revoked

    # --- revocation tombstones -----------------------------------------

    def revoke(self, ip: str, did: str = "") -> None:
        """Tombstone the identity behind `ip` (dissociate).

        The tombstone matches by ip OR by did, so a disconnected
        browser stays out even when its DHCP lease (hence its ip)
        changes. Persisted; cleared by unrevoke() or rotate().
        """
        did = _clean_did(did)
        with self._lock:
            if any(r.get("ip") == ip or (did and r.get("did") == did)
                   for r in self._revoked):
                return  # this identity is already tombstoned
            self._revoked.append({"ip": ip, "did": did})
            if len(self._revoked) > MAX_REVOKED:
                self._revoked = self._revoked[-MAX_REVOKED:]
            self._save_locked()

    def is_revoked(self, ip: str, did: str = "") -> bool:
        """True when a tombstone matches this ip or this (non-empty) did."""
        did = _clean_did(did)
        with self._lock:
            return any(r.get("ip") == ip or (did and r.get("did") == did)
                       for r in self._revoked)

    def unrevoke(self, ip: str, did: str = "") -> None:
        """Clear every tombstone matching this ip or did (explicit re-pair)."""
        did = _clean_did(did)
        with self._lock:
            keep = [r for r in self._revoked
                    if not (r.get("ip") == ip or (did and r.get("did") == did))]
            if len(keep) != len(self._revoked):
                self._revoked = keep
                self._save_locked()
