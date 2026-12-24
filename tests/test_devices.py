"""Tests for the device registry: token, persistence, dedup, UA parsing."""
import http.client
import json
import os
import sys
import tempfile
import time
from unittest import mock

from tests.conftest import (TestResult, _start_server, urlopen, _url,
                            SSL_CONTEXT, ip)
from opendrop.security.devices import (MAX_DEVICES, MAX_DID_LEN,
                                       MAX_REVOKED, MAX_UA_LEN,
                                       DeviceRegistry, parse_user_agent)
from opendrop.server.errors import DeviceLimitError, format_error_response
from opendrop.server.rate_limit import limiter_session
from opendrop.server.server import (OpenDropHandler, _redact_secrets,
                                    _is_trusted_proxy_peer,
                                    _parse_forwarded_ip)

r = TestResult()


def test_registry_core():
    print("--- DeviceRegistry (unit) ---\n")
    d = tempfile.mkdtemp(prefix="od_reg_")
    reg = DeviceRegistry(d)
    path = os.path.join(d, "devices.json")

    r.check("new registry: token is 32 alnum",
            len(reg.token) == 32 and reg.token.isalnum(), reg.token)
    r.check("new registry: file NOT written yet", not os.path.exists(path))
    r.check("new registry: nothing registered", not reg.is_registered("1.2.3.4"))

    reg.register("1.2.3.4", ua="UA1", did="dX")
    r.check("register: file written on first mutation", os.path.exists(path))
    rec = reg.get("1.2.3.4")
    r.check("register: record fields", rec["ua"] == "UA1" and rec["did"] == "dX"
            and rec["share_info"] is False and bool(rec["added_at"]), rec)

    reg.register("1.2.3.4", ua="UA2", did="dX", share_info=True)
    rec = reg.get("1.2.3.4")
    r.check("upsert: share_info=True applied", rec["share_info"] is True)
    reg.register("1.2.3.4", ua="UA3", did="dX")
    r.check("upsert: share_info=None keeps existing", reg.get("1.2.3.4")["share_info"] is True)

    reg.register("5.5.5.5", did="dX")
    r.check("did dedup: old IP record removed",
            not reg.is_registered("1.2.3.4") and reg.is_registered("5.5.5.5"))
    r.check("did dedup: exactly one device", len(reg.list_devices()) == 1)

    # Dissociation tombstones: the pairing token a disconnected browser
    # still stores must never heal that identity back into the registry
    # (only an explicit re-pair or a reset may).
    reg.revoke("5.5.5.5", "dX")
    r.check("revoke: ip+did tombstoned", reg.is_revoked("5.5.5.5", "dX"))
    r.check("revoke: same identity at a NEW ip blocked too",
            reg.is_revoked("7.7.7.7", "dX"))
    r.check("revoke: other identities unaffected",
            not reg.is_revoked("8.8.8.8", "OTHERDID")
            and not reg.is_revoked("8.8.8.8", ""))
    r.check("revoke: persisted across a reload",
            DeviceRegistry(d).is_revoked("5.5.5.5", "dX"))

    tok = reg.token
    r.check("rotate: token changes", reg.rotate() != tok)
    r.check("rotate: devices kept", reg.is_registered("5.5.5.5"))
    r.check("rotate: tombstones cleared (reset amnesty)",
            not reg.is_revoked("5.5.5.5", "dX"))
    r.check("remove: unknown ip False", reg.remove("9.9.9.9") is False)
    r.check("remove: known ip True", reg.remove("5.5.5.5") is True)

    reloaded = DeviceRegistry(d)
    r.check("persistence: token and empty list after remove",
            len(reloaded.token) == 32 and reloaded.list_devices() == [])
    if os.name != "nt":
        r.check("devices.json is private (0600)",
                (os.stat(path).st_mode & 0o077) == 0,
                oct(os.stat(path).st_mode))
    with mock.patch("opendrop.security.devices.os.replace",
                    side_effect=OSError("disk full")):
        reg.register("6.6.6.6", did="dY")
    r.check("failed devices.json replace removes its temp file",
            not os.path.exists(path + ".tmp"))

    # --- Registry hardening (audit 1.2): bounds, sanitization, no rewrite --
    oversized_dir = tempfile.mkdtemp(prefix="od_reg_bounds_")
    oversized_path = os.path.join(oversized_dir, "devices.json")
    with open(oversized_path, "w", encoding="utf-8") as f:
        json.dump({
            "device_token": "tok-bounds",
            "devices": {
                f"10.0.0.{i}": {
                    "ua": "U" * (MAX_UA_LEN + 50),
                    "did": "D" * (MAX_DID_LEN + 50),
                    "share_info": True,
                    "added_at": f"2026-01-01T00:00:{i:02d}",
                }
                for i in range(MAX_DEVICES + 10)
            },
            "revoked": [{"ip": f"192.0.2.{i}", "did": "R" * (MAX_DID_LEN + 9)}
                        for i in range(MAX_REVOKED + 10)] + [{"bad": 1}],
        }, f)
    loaded = DeviceRegistry(oversized_dir)
    recs = loaded.list_devices()
    r.check("load caps oversized devices registry", len(recs) == MAX_DEVICES,
            len(recs))
    r.check("load truncates oversized UA/DID fields",
            all(len(x["ua"]) <= MAX_UA_LEN
                and len(x["did"]) <= MAX_DID_LEN for x in recs))
    r.check("loaded registry keeps newest records",
            not loaded.is_registered("10.0.0.0")
            and loaded.is_registered(f"10.0.0.{MAX_DEVICES + 9}"))
    r.check("load caps and sanitizes tombstones",
            len(loaded._revoked) == MAX_REVOKED
            and all(len(x["did"]) <= MAX_DID_LEN for x in loaded._revoked))
    # Registered DID lookup and pristine detection gate token self-heal.
    r.check("known_did finds a loaded identity only when non-empty",
            loaded.known_did(recs[-1]["did"]) is True
            and loaded.known_did("") is False
            and loaded.known_did("UNKNOWN") is False)
    r.check("loaded registry with devices/tombstones is not pristine",
            loaded.is_pristine() is False)

    bounded_dir = tempfile.mkdtemp(prefix="od_reg_bounded_")
    bounded = DeviceRegistry(bounded_dir)
    r.check("fresh empty registry is pristine", bounded.is_pristine() is True)
    bounded.register("10.1.0.1", ua="u" * 5000, did="d" * 5000)
    rec_b = bounded.get("10.1.0.1")
    r.check("register truncates oversized UA/DID",
            len(rec_b["ua"]) <= MAX_UA_LEN
            and len(rec_b["did"]) <= MAX_DID_LEN)
    for i in range(MAX_DEVICES + 10):
        bounded.register(f"10.1.1.{i}", did=f"did-{i}")
    r.check("register caps the live device count", len(bounded.list_devices())
            == MAX_DEVICES, len(bounded.list_devices()))
    r.check("register refuses a new device at capacity (no eviction)",
            bounded.register("10.1.9.9", did="over-cap") is False
            and not bounded.is_registered("10.1.9.9")
            and bounded.is_registered("10.1.1.0")
            and len(bounded.list_devices()) == MAX_DEVICES)
    r.check("known did still moves at capacity (dedupe frees the slot)",
            bounded.register("10.9.9.9", did="did-0") is True
            and not bounded.is_registered("10.1.1.0")
            and bounded.is_registered("10.9.9.9")
            and len(bounded.list_devices()) == MAX_DEVICES)
    for i in range(MAX_REVOKED + 10):
        bounded.revoke(f"10.2.1.{i}", f"rev-{i}")
    r.check("revoke caps/dedupes tombstones", len(bounded._revoked)
            == MAX_REVOKED, len(bounded._revoked))

    # Unchanged re-proofs (every authenticated request) must not rewrite
    # devices.json: compare raw bytes before/after.
    bounded.save()
    before = open(os.path.join(bounded_dir, "devices.json"), "rb").read()
    same_ip = bounded.list_devices()[-1]["ip"]
    same_rec = bounded.get(same_ip)
    bounded.register(same_ip, ua=same_rec["ua"], did=same_rec["did"])
    bounded.set_share_info(same_ip, same_rec["share_info"])
    after = open(os.path.join(bounded_dir, "devices.json"), "rb").read()
    r.check("unchanged register/prefs leaves devices.json byte-identical",
            before == after)
    for dpath in (oversized_dir, bounded_dir):
        for name in os.listdir(dpath):
            try:
                os.remove(os.path.join(dpath, name))
            except OSError:
                pass
        try:
            os.rmdir(dpath)
        except OSError:
            pass

    r.check("parse UA: iPhone/Safari",
            parse_user_agent("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
                             "Mobile/15E148 Safari/604.1")
            == {"device": "iPhone", "browser": "Safari", "os": "iOS"})
    r.check("parse UA: empty -> all empty",
            parse_user_agent("") == {"device": "", "browser": "", "os": ""})


def _get(port, path, headers=None):
    # Local http.client GET (no cross-suite import from tests.test_routes).
    conn = http.client.HTTPSConnection(ip, port, context=SSL_CONTEXT, timeout=15)
    try:
        conn.request("GET", path, headers=headers or {})
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def _post(port, path):
    # Local http.client POST (no cross-suite import from test_routes).
    # A User-Agent header is sent on purpose: browsers always send one,
    # and the pair route stores it in the device record (bare
    # http.client would send none).
    conn = http.client.HTTPSConnection(ip, port, context=SSL_CONTEXT, timeout=15)
    try:
        conn.request("POST", path, headers={"User-Agent": "OpenDrop-Test/1.0"})
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def test_auth_heal():
    print("--- Registered IP + device-token heal ---\n")
    server, port, token = _start_server()
    try:
        status, headers, body = _get(port, "/api/files")
        r.check("unregistered IP, no token = 403", status == 403, status)

        server.devices.register("127.0.0.1", ua="test")
        # Audit 1.2: a registered IP alone is NOT a credential (a DHCP
        # lease moves between devices). The long-lived device token is.
        status, _, _ = _get(port, "/api/files")
        r.check("registered IP, no credential = 403", status == 403, status)
        status, _, _ = _get(port, "/api/quota")
        r.check("quota: registered IP without credential = 403",
                status == 403, status)
        status, _, body = _get(port, "/api/quota?device=" + server.devices.token
                               + "&did=test")
        data = json.loads(body)
        r.check("quota: device token accepted + resynced",
                status == 200 and data.get("device") == server.devices.token, data)
        r.check("quota: pairing flag present and False",
                data.get("pairing") is False, data)
        status, _, _ = _get(port, "/qr?device=" + server.devices.token + "&did=test")
        r.check("GET /qr with device token = 403 (main token only)", status == 403, status)
        status, _, body = _get(port, "/qr?token=" + token)
        r.check("GET /qr with main token = 200 PNG",
                status == 200 and body[:8] == b"\x89PNG\r\n\x1a\n", status)
        # Task 2 isolation: the registry must live under the temp config
        # dir, never under the real user config dir.
        r.check("config isolated: devices.json under temp dir",
                os.path.exists(os.path.join(server.config_dir, "devices.json")))
    finally:
        server.shutdown(); server.server_close()

    server2, port2, token2 = _start_server()
    try:
        server2.devices.register("9.9.9.9", did="DID-OLD")
        status, _, _ = _get(port2, "/api/files?device=" + server2.devices.token
                            + "&did=DID-OLD")
        r.check("device param heals unregistered IP = 200", status == 200, status)
        r.check("heal: this IP now registered", server2.devices.is_registered("127.0.0.1"))
        r.check("heal: stale old-IP record with same did removed",
                not server2.devices.is_registered("9.9.9.9"))
        status, _, _ = _get(port2, "/api/files?device=0000")
        r.check("registered IP + invalid device param = 403 (no implicit trust)",
                status == 403, status)
    finally:
        server2.shutdown(); server2.server_close()

    server3, port3, _ = _start_server()
    try:
        status, _, _ = _get(port3, "/api/files?device=0000")
        r.check("unregistered IP + invalid device param + no token = 403",
                status == 403, status)
    finally:
        server3.shutdown(); server3.server_close()


def test_pair_status_prefs():
    print("--- Pair / status / prefs ---\n")
    server, port, token = _start_server()
    try:
        status, _, body = _get(port, "/api/device/status")
        r.check("status without token from unregistered IP = 403",
                status == 403, status)

        status, _, body = _post(port, "/api/device/prefs?share_info=1")
        r.check("prefs from unregistered IP = 403", status == 403, status)

        # The desktop holds the pairing window open while its QR/link is
        # displayed; without it even a valid device token is refused.
        status, _, _ = _post(port, "/api/device/pair?device="
                             + server.devices.token + "&share_info=1&did=DID-A")
        r.check("pair with valid token but closed window = 403", status == 403, status)
        r.check("pair closed window registered nothing",
                not server.devices.is_registered("127.0.0.1"))
        status, _, _ = _post(port, "/api/device/pairing?token=" + token)
        r.check("POST /api/device/pairing opens the window", status == 200, status)
        status, _, body = _post(port, "/api/device/pair?device="
                                + server.devices.token + "&share_info=1&did=DID-A")
        data = json.loads(body)
        r.check("pair valid token = 200 + fresh session token",
                status == 200 and len(data.get("token", "")) == 32, data)
        r.check("pair: IP registered, UA stored, share_info True",
                server.devices.is_registered("127.0.0.1")
                and bool(server.devices.get("127.0.0.1")["ua"])
                and server.devices.get("127.0.0.1")["share_info"] is True)

        status, _, body = _get(port, "/api/device/status?token=" + data["token"]
                               + "&device=" + server.devices.token + "&did=DID-A")
        s = json.loads(body)
        r.check("status: associated + device_token + share_info",
                s.get("associated") is True and s.get("device_token") == server.devices.token
                and s.get("share_info") is True and s.get("my_ip") == "127.0.0.1", s)

        # Audit 1.2: a guest session token created at the same (paired) IP
        # must neither see the pairing token nor change pairing prefs.
        guest = server.sessions.create(ip=ip)
        status, _, body = _get(port, "/api/device/status?token=" + guest)
        gs = json.loads(body)
        r.check("guest session at paired IP: no device_token/share_info",
                status == 200 and gs.get("associated") is True
                and "device_token" not in gs and "share_info" not in gs, gs)
        status, _, body = _get(port, "/api/quota?token=" + guest)
        q = json.loads(body)
        r.check("guest session at paired IP: no device token in quota",
                status == 200 and "device" not in q, q)
        status, _, _ = _post(port, "/api/device/prefs?share_info=0&token=" + guest)
        r.check("prefs: guest session token refused (403)", status == 403, status)

        status, _, _ = _post(port, "/api/device/pair?device=WRONG")
        r.check("pair invalid device token = 403", status == 403, status)

        status, _, _ = _post(port, "/api/device/prefs?share_info=0&device="
                             + server.devices.token + "&did=DID-A")
        r.check("prefs: share_info flipped off with device token",
                status == 200 and server.devices.get("127.0.0.1")["share_info"] is False,
                status)
    finally:
        server.shutdown(); server.server_close()

    server2, port2, _ = _start_server()   # fresh: rate limit clean
    try:
        limiter_session.reset()
        got429 = 0
        for _ in range(6):
            st, _, _ = _post(port2, "/api/device/pair?device=WRONG")
            if st == 429: got429 += 1
        r.check("pair: 6th attempt in the window = 429", got429 >= 1, got429)
    finally:
        limiter_session.reset()
        server2.shutdown(); server2.server_close()


def test_desktop_endpoints():
    print("--- Desktop-only endpoints / dissociate / pairing ---\n")
    server, port, token = _start_server(session_code="ABC234")
    try:
        status, _, body = _post(port, "/api/session/unlock?code=ABC234")
        guest = json.loads(body)["token"]
        status, _, _ = _get(port, "/qr?token=" + guest)
        r.check("GET /qr with guest session token = 403 (main token only)",
                status == 403, status)

        status, _, _ = _get(port, "/api/devices")
        r.check("GET /api/devices no token = 403", status == 403, status)
        status, _, _ = _get(port, "/api/devices?token=" + guest)
        r.check("GET /api/devices guest session token = 403 (main token only)",
                status == 403, status)
        status, _, body = _get(port, "/api/devices?token=" + token)
        data = json.loads(body)
        r.check("GET /api/devices main token = 200 with device_token+pairing+devices",
                status == 200 and data.get("device_token") == server.devices.token
                and data.get("pairing") is False and isinstance(data.get("devices"), list), data)

        server.devices.register("127.0.0.1", did="D1")
        status, _, body = _post(port, "/api/device/pairing?token=" + token)
        r.check("POST /api/device/pairing = 200", status == 200, json.loads(body))
        r.check("pairing deadline uses the monotonic clock",
                abs(server.pairing_until - (time.monotonic() + 60)) <= 2
                and abs(server.pairing_until - time.time()) > 60,
                server.pairing_until)
        status, _, body = _get(port, "/api/quota?token=" + guest)
        r.check("quota reports pairing window open", json.loads(body).get("pairing") is True)
        server.pairing_until = 0
        status, _, body = _get(port, "/api/quota?token=" + guest)
        r.check("quota reports pairing window closed after expiry",
                json.loads(body).get("pairing") is False)

        # the guest session was created by the unlock above, from 127.0.0.1
        # (the main session has ip=None, created before any request)
        status, _, _ = _get(port, "/api/files?token=" + guest)
        r.check("guest token valid before dissociate", status == 200, status)
        tok_before = server.devices.token
        status, _, _ = _post(port, "/api/device/dissociate?token=" + token + "&ip=127.0.0.1")
        r.check("dissociate = 200, record gone", status == 200
                and not server.devices.is_registered("127.0.0.1"))
        r.check("dissociate: token NOT rotated (reset-only rule)",
                server.devices.token == tok_before, server.devices.token)
        status, _, _ = _get(port, "/api/files?token=" + guest)
        r.check("Review2: that IP's session invalidated by dissociate", status == 403, status)
        status, _, _ = _get(port, "/api/files?token=" + token)
        r.check("Review2: main/QR session SURVIVES dissociate", status == 200, status)

        # Fix: Disconnect must stick. The browser that was just removed
        # still stores the pairing token (it only rotates via reset) and
        # sends it on every request - that heal must be refused now, and
        # only an explicit re-pair may bring the device back.
        status, _, _ = _get(port, "/api/quota?device=" + tok_before
                            + "&did=D1&token=" + guest)
        r.check("dissociate sticks: stored device token refused (403)",
                status == 403, status)
        r.check("dissociate sticks: no heal re-registered the IP",
                not server.devices.is_registered("127.0.0.1"))
        # A closed pairing window refuses even the right device token and
        # must not clear the Disconnect tombstone.
        status, _, _ = _post(port, "/api/device/pair?device=" + tok_before
                             + "&did=D1")
        r.check("pair with closed window after dissociate = 403",
                status == 403, status)
        r.check("closed-window pair keeps tombstone and leaves registry empty",
                server.devices.is_revoked("127.0.0.1", "D1")
                and not server.devices.is_registered("127.0.0.1"))
        # A self-heal attempt from another IP with a fresh DID is refused
        # while the tombstone exists (not pristine, not a known DID).
        server.trust_proxy = True
        status, _, _ = _get(port, "/api/quota?device=" + tok_before + "&did=NEWDID",
                            headers={"X-Forwarded-For": "10.9.9.9"})
        r.check("dissociate sticks: new IP + new DID cannot self-heal",
                status == 403 and not server.devices.is_registered("10.9.9.9"),
                status)
        r.check("refused self-heal keeps the tombstone",
                server.devices.is_revoked("127.0.0.1", "D1"))
        server.trust_proxy = False
        status, _, _ = _post(port, "/api/device/pairing?token=" + token)
        r.check("re-pair needs the pairing window open", status == 200, status)
        status, _, body = _post(port, "/api/device/pair?device=" + tok_before
                                + "&did=D1")
        r.check("explicit re-pair after dissociate = 200, record back",
                status == 200 and server.devices.is_registered("127.0.0.1"),
                (status, body))
        r.check("re-pair clears the tombstone",
                not server.devices.is_revoked("127.0.0.1", "D1"))
        status, _, _ = _get(port, "/api/files?device=" + tok_before + "&did=D1")
        r.check("after re-pair: the stored device token heals again",
                status == 200, status)
    finally:
        limiter_session.reset()
        server.shutdown(); server.server_close()

    # Dissociate auth without the desktop's main token.
    server2, port2, token2 = _start_server(session_code="ABC234")
    try:
        status, _, _ = _post(port2, "/api/device/dissociate")
        r.check("dissociate from unregistered IP, no token = 403", status == 403, status)

        status, _, body = _post(port2, "/api/session/unlock?code=ABC234")
        guest2 = json.loads(body)["token"]
        server2.devices.register("127.0.0.1", did="SELF")
        status, _, _ = _post(port2, "/api/device/dissociate?token=" + guest2)
        r.check("self-dissociation: guest session token refused (403)",
                status == 403 and server2.devices.is_registered("127.0.0.1"), status)
        status, _, _ = _post(port2, "/api/device/dissociate?device="
                             + server2.devices.token + "&did=SELF")
        r.check("self-dissociation: device token removes record",
                status == 200 and not server2.devices.is_registered("127.0.0.1"),
                status)
    finally:
        limiter_session.reset()
        server2.shutdown(); server2.server_close()


def test_device_heal_bounds():
    print("--- Device token heal bounds / proxy abuse ---\n")
    server, port, token = _start_server()
    try:
        server.trust_proxy = True
        server.devices.register("10.0.0.1", ua="", did="MOVE")
        tok = server.devices.token
        status, _, _ = _get(port, "/api/quota?device=" + tok + "&did=MOVE",
                            headers={"X-Forwarded-For": "10.0.0.2"})
        r.check("known did at a moved IP heals (DHCP move)",
                status == 200 and server.devices.is_registered("10.0.0.2")
                and not server.devices.is_registered("10.0.0.1"), status)

        dev_path = os.path.join(server.config_dir, "devices.json")
        with open(dev_path, "rb") as f:
            before = f.read()
        statuses = []
        for _ in range(4):
            st, _, _ = _get(port, "/api/quota?device=" + tok + "&did=MOVE",
                            headers={"X-Forwarded-For": "10.0.0.2"})
            statuses.append(st)
        with open(dev_path, "rb") as f:
            after = f.read()
        r.check("repeated device-auth requests answer 200",
                statuses == [200, 200, 200, 200], statuses)
        r.check("repeated device-auth requests leave devices.json unchanged",
                before == after)

        status, _, _ = _get(port, "/api/quota?device=" + tok + "&did=BRANDNEW",
                            headers={"X-Forwarded-For": "10.0.0.99"})
        r.check("token alone cannot self-pair a brand-new did",
                status == 403 and not server.devices.is_registered("10.0.0.99"),
                status)

        spoof_statuses = []
        for i in range(3, 63):
            st, _, _ = _get(port, "/api/quota?device=" + tok + "&did=MOVE",
                            headers={"X-Forwarded-For": f"10.0.0.{i}"})
            spoof_statuses.append(st)
        r.check("60 spoofed XFF moves all accepted as known did",
                spoof_statuses == [200] * 60, spoof_statuses[:5])
        r.check("spoofed XFF entries do not grow the registry",
                len(server.devices.list_devices()) == 1
                and server.devices.is_registered("10.0.0.62"),
                [d["ip"] for d in server.devices.list_devices()])
    finally:
        server.shutdown(); server.server_close()


def test_proxy_helpers():
    print("--- trust_proxy peer / X-Forwarded-For helpers ---\n")
    r.check("loopback IPv4 peer is trusted for XFF",
            _is_trusted_proxy_peer("127.0.0.1") is True
            and _is_trusted_proxy_peer("127.0.0.2") is True)
    r.check("loopback IPv6 and IPv4-mapped peers are trusted",
            _is_trusted_proxy_peer("::1") is True
            and _is_trusted_proxy_peer("::ffff:127.0.0.1") is True)
    r.check("LAN peers are never trusted for XFF",
            not _is_trusted_proxy_peer("192.168.1.50")
            and not _is_trusted_proxy_peer("10.0.0.2")
            and not _is_trusted_proxy_peer("2001:db8::1")
            and not _is_trusted_proxy_peer("") and not _is_trusted_proxy_peer("bad"))
    r.check("XFF parsing takes the rightmost valid IP literal",
            _parse_forwarded_ip("198.51.100.1, 203.0.113.7") == "203.0.113.7"
            and _parse_forwarded_ip(" 203.0.113.7 ") == "203.0.113.7"
            and _parse_forwarded_ip("203.0.113.7, not-an-ip") is None
            and _parse_forwarded_ip("") is None)

    fake = mock.Mock()
    fake.server = mock.Mock(trust_proxy=True)
    fake.client_address = ("192.168.1.50", 5555)
    fake.headers = {"X-Forwarded-For": "203.0.113.7"}
    r.check("XFF ignored from a non-loopback TCP peer",
            OpenDropHandler._get_client_ip(fake) == "192.168.1.50")
    fake.client_address = ("127.0.0.1", 5555)
    r.check("XFF honored from a loopback proxy peer",
            OpenDropHandler._get_client_ip(fake) == "203.0.113.7")
    fake.server.trust_proxy = False
    r.check("XFF ignored when trust_proxy is off",
            OpenDropHandler._get_client_ip(fake) == "127.0.0.1")


def test_device_limit():
    print("--- Device registry limit / pairing refusal ---\n")
    limiter_session.reset()
    server, port, token = _start_server()
    try:
        for i in range(MAX_DEVICES):
            server.devices.register(f"10.5.{i // 250}.{i % 250 + 1}",
                                    did=f"FULL-{i}")
        r.check("registry filled to MAX_DEVICES",
                len(server.devices.list_devices()) == MAX_DEVICES)
        status, _, _ = _post(port, "/api/device/pairing?token=" + token)
        r.check("pairing window opened before capacity test", status == 200, status)
        status, _, body = _post(port, "/api/device/pair?device="
                                + server.devices.token
                                + "&did=NEWDID&share_info=1")
        data = json.loads(body)
        r.check("pair on full registry = 409 Device limit reached",
                status == 409 and data.get("error") == "Device limit reached",
                (status, data))
        r.check("full-registry refusal registers nothing and evicts nobody",
                not server.devices.is_registered("127.0.0.1")
                and len(server.devices.list_devices()) == MAX_DEVICES)
        r.check("device limit error is translated in French",
                format_error_response(DeviceLimitError(), "fr").get("error")
                == "Limite d'appareils atteinte",
                format_error_response(DeviceLimitError(), "fr"))
        # The refused attempt kept the pairing window open: free a slot and
        # retry without reopening it.
        victim = server.devices.list_devices()[0]["ip"]
        status, _, _ = _post(port, "/api/device/dissociate?token=" + token
                             + "&ip=" + victim)
        r.check("dissociate frees a slot", status == 200, status)
        status, _, body = _post(port, "/api/device/pair?device="
                                + server.devices.token
                                + "&did=NEWDID&share_info=1")
        r.check("retry in the same window succeeds after freeing a slot",
                status == 200 and server.devices.is_registered("127.0.0.1"),
                (status, body[:200]))
        status, _, _ = _post(port, "/api/device/pair?device="
                             + server.devices.token + "&did=SECOND")
        r.check("successful pair consumes the single-use window",
                status == 403, status)
    finally:
        limiter_session.reset()
        server.shutdown(); server.server_close()


def test_reset(r):
    server, port, token = _start_server(session_code="ABC234")
    try:
        status, _, _ = _get(port, "/api/files?device=" + server.devices.token + "&did=DID-RESET")
        r.check("reset: setup registered 127.0.0.1",
                status == 200 and server.devices.is_registered("127.0.0.1"))
        status, _, body = _post(port, "/api/session/unlock?code=ABC234")
        guest = json.loads(body)["token"]
        tok_before = server.devices.token
        status, _, body = _post(port, "/api/device/reset?token=" + token)
        data = json.loads(body)
        r.check("reset: 200", status == 200, status)
        r.check("reset: token rotated + new one returned",
                server.devices.token != tok_before
                and data.get("device_token") == server.devices.token, data)
        r.check("reset: all device records removed",
                not server.devices.is_registered("127.0.0.1"))
        status, _, _ = _get(port, "/api/files?token=" + guest)
        r.check("reset: that IP's sessions invalidated", status == 403, status)
        status, _, _ = _get(port, "/api/files?token=" + token)
        r.check("reset: main session survives", status == 200, status)
        tok2 = server.devices.token
        status, _, body2 = _post(port, "/api/device/reset?token=" + token)
        d2 = json.loads(body2)
        r.check("reset: works with no devices too",
                status == 200 and d2.get("device_token") != tok2,
                (status, d2))
    finally:
        server.shutdown(); server.server_close()


def test_settings():
    print("--- POST /api/settings + redaction ---\n")
    server, port, token = _start_server()
    try:
        cfg_path = os.path.join(server.config_dir, "config.json")
        dev_path = os.path.join(server.config_dir, "devices.json")
        server.devices.register("127.0.0.1", did="D1")   # writes devices.json
        dev_before = open(dev_path, "rb").read()

        status, _, _ = _post(port, "/api/settings?lang=fr&theme=light")
        r.check("settings from registered IP with NO credential = 403",
                status == 403, status)
        r.check("settings: rejected request wrote no config",
                not os.path.exists(cfg_path))
        # First device-authenticated save (also stores the request UA once),
        # then snapshot the registry and check a second save leaves it
        # byte-identical.
        status, _, body = _post(port, "/api/settings?lang=fr&theme=light&device="
                                + server.devices.token + "&did=D1")
        r.check("settings with device token = 200", status == 200, status)
        r.check("settings: live-set lang+theme",
                server.language == "fr" and server.theme == "light")
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        r.check("settings: persisted to config.json in config_dir",
                cfg.get("language") == "fr" and cfg.get("theme") == "light", cfg)
        dev_before = open(dev_path, "rb").read()
        status, _, _ = _post(port, "/api/settings?lang=fr&theme=dark&device="
                             + server.devices.token + "&did=D1")
        r.check("settings: second save with device token = 200",
                status == 200 and server.theme == "dark", status)
        r.check("Review3: devices.json byte-identical after settings write",
                open(dev_path, "rb").read() == dev_before)
    finally:
        server.shutdown(); server.server_close()

    server2, port2, token2 = _start_server(session_code="XYZ789")
    try:
        status, _, body = _post(port2, "/api/session/unlock?code=XYZ789")
        guest = json.loads(body)["token"]
        status, _, _ = _post(port2, "/api/settings?lang=fr&token=" + guest)
        r.check("Review5: code-unlocked guest from unpaired IP = 403", status == 403, status)
        # Amendment 1 (task 3 review): the same guest token must get the
        # privacy-guaranteed status answer from an unregistered IP:
        # associated=False, and the device token / share_info stay absent.
        status, _, body = _get(port2, "/api/device/status?token=" + guest)
        s = json.loads(body)
        r.check("Review1: guest status unregistered IP = 200, associated False, "
                "no device_token/share_info",
                status == 200 and s.get("associated") is False
                and "device_token" not in s and "share_info" not in s, s)
        status, _, _ = _post(port2, "/api/settings?lang=fr&token=" + token2)
        r.check("settings: main token works from unregistered IP", status == 200, status)
    finally:
        server2.shutdown(); server2.server_close()

    r.check("redaction: device token hidden in logs",
            _redact_secrets("GET /api/files?device=SECRET123&did=D1")
            == "GET /api/files?device=***&did=D1")


def test_devices():
    test_registry_core()
    test_proxy_helpers()
    test_auth_heal()
    test_pair_status_prefs()
    test_desktop_endpoints()
    test_device_heal_bounds()
    test_device_limit()
    test_reset(r)
    test_settings()
    return r.summary()


if __name__ == "__main__":
    sys.exit(0 if test_devices() else 1)
