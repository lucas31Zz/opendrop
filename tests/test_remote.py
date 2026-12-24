"""Tests for remote phone access: code, scoped tokens, screenshots, uploads.

The remote feature lets a phone open a PC-generated code to view live PC
information, request per-monitor screenshots and send files to destination
folders configured on the desktop. These tests pin the access contract:

- the code lives in its own remote.json, is generated on first start and
  rotates ONLY through the desktop main-token route (never a remote token)
- a phone gets a scoped rtoken; regular routes reject it, main-token routes
  reject it, and rotation/disconnect kills it
- screenshots are returned as PNG bytes and never leave files on the PC
- remote uploads stage outside every destination, copy to the selected
  destination folders only, cap a send at 10 folders, and clean up staging
"""
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from opendrop.config.config import load_config, save_config
from opendrop.remote import screen as screen_module
from opendrop.remote import uploads as uploads_module
from opendrop.remote.screen import (ScreenCaptureUnavailable, ScreenNotFound,
                                    _decode_windows_png, _normalize_monitors)
from opendrop.remote.uploads import (MAX_DESTINATIONS, STAGING_MAX_AGE,
                                     RemoteUploadStore, UploadAccessError)
from opendrop.security import remote as remote_module
from opendrop.security.remote import (REMOTE_CODE_ALPHABET, RemoteAccess,
                                      format_remote_code, generate_remote_code,
                                      normalize_remote_code)
from opendrop.server import server as server_module
from opendrop.server.errors import DiskError, QuotaExceededError
from opendrop.server.quota import QuotaTracker
from opendrop.server.rate_limit import (limiter_general, limiter_part,
                                        limiter_remote, limiter_screenshot,
                                        limiter_stream, limiter_upload)
from tests.conftest import (SSL_CONTEXT, _WORKSPACE, TestResult, _start_server,
                            dd, ip)

r = TestResult()

PNG_BYTES = (b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR"
             + b"\x00" * 17)
CODE_RE = re.compile(r"^[2-9A-HJKMNP-Z]{4}-[2-9A-HJKMNP-Z]{4}$")


def _request(port, method, path, body=b"", content_type=None):
    conn = http.client.HTTPSConnection(ip, port, context=SSL_CONTEXT,
                                       timeout=20)
    try:
        headers = {}
        if content_type:
            headers["Content-Type"] = content_type
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def _get(port, path):
    return _request(port, "GET", path)


def _json(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}


def _reset_limiters():
    limiter_general.reset()
    limiter_upload.reset()
    limiter_part.reset()
    limiter_remote.reset()
    limiter_screenshot.reset()
    limiter_stream.reset()


def _unlock(port, code):
    from urllib.parse import quote
    status, _headers, body = _request(
        port, "POST", f"/api/remote/unlock?code={quote(code)}", b"")
    return status, _json(body)


def _remote(state_token, rtoken=None):
    q = f"rtoken={rtoken}" if rtoken is not None else "token=" + state_token
    return q


def _remote_upload(port, rtoken, upload_id, name, content, offset=0,
                   total=None, last=1, dest=None, cancel=False):
    from urllib.parse import quote
    if cancel:
        path = (f"/api/remote/upload?rtoken={quote(rtoken)}"
                f"&upload={upload_id}&cancel=1&name={quote(name)}")
        return _request(port, "POST", path, b"")
    if total is None:
        total = len(content)
    boundary = "----TEST"
    body = (
        b"--" + boundary.encode() + b"\r\n"
        b'Content-Disposition: form-data; name="file"; filename="' +
        name.encode() + b'"\r\n'
        b"Content-Type: application/octet-stream\r\n\r\n"
        + content +
        b"\r\n--" + boundary.encode() + b"--\r\n"
    )
    path = (f"/api/remote/upload?rtoken={quote(rtoken)}&upload={upload_id}"
            f"&name={quote(name)}&offset={offset}&total={total}&last={last}")
    if dest is not None:
        path += "&dest=" + quote(str(dest))
    return _request(port, "POST", path, body,
                    f"multipart/form-data; boundary={boundary}")


# --------------------------------------------------------------- unit tests

def _remote_access_unit_tests():
    print("--- RemoteAccess (unit) ---\n")
    tmp = tempfile.mkdtemp(prefix="od_remote_unit_", dir=_WORKSPACE)
    try:
        samples = [generate_remote_code() for _ in range(80)]
        r.check("generated codes: 8 chars from the alphabet",
                all(len(c) == 8 and all(ch in REMOTE_CODE_ALPHABET for ch in c)
                    for c in samples), samples[:3])
        r.check("alphabet excludes ambiguous O/0/I/1/L",
                not any(ch in "O0I1L" for ch in REMOTE_CODE_ALPHABET),
                REMOTE_CODE_ALPHABET)
        r.check("generated codes are not identical",
                len(set(samples)) > 70, len(set(samples)))

        r.check("format_remote_code groups 4-4",
                format_remote_code("ABCDEFGH") == "ABCD-EFGH",
                format_remote_code("ABCDEFGH"))
        r.check("format_remote_code leaves short strings alone",
                format_remote_code("ABC") == "ABC")
        r.check("normalize strips separators and uppercases",
                normalize_remote_code(" abcd-efgh \t") == "ABCDEFGH",
                normalize_remote_code(" abcd-efgh \t"))
        r.check("normalize rejects non-strings",
                normalize_remote_code(None) == ""
                and normalize_remote_code(123) == "")
        r.check("normalize keeps out-of-alphabet chars (no silent drop)",
                normalize_remote_code("AB0D-EFGH") == "AB0DEFGH")

        ra = RemoteAccess(tmp)
        code_path = os.path.join(tmp, "remote.json")
        r.check("first start creates remote.json", os.path.isfile(code_path))
        with open(code_path, encoding="utf-8") as f:
            saved = json.load(f)
        r.check("remote.json holds code + rotated_at",
                isinstance(saved.get("code"), str)
                and isinstance(saved.get("rotated_at"), (int, float)), saved)
        r.check("code has the grouped format", bool(CODE_RE.match(ra.code)),
                ra.code)

        r.check("validate_code accepts the displayed code",
                ra.validate_code(ra.code))
        raw = ra.code.replace("-", "")
        r.check("validate_code accepts the raw code", ra.validate_code(raw))
        r.check("validate_code accepts lowercase/spaces",
                ra.validate_code(raw.lower())
                and ra.validate_code(raw[:4] + " " + raw[4:]))
        r.check("validate_code rejects wrong length",
                not ra.validate_code(raw[:7])
                and not ra.validate_code(raw + "A"))
        r.check("validate_code rejects a wrong code",
                not ra.validate_code("2222-2222"
                                     if ra.code != "2222-2222"
                                     else "3333-3333"))
        r.check("validate_code rejects junk",
                not ra.validate_code(None)
                and not ra.validate_code(12345678)
                and not ra.validate_code(""))

        # Persistence across starts: same code, same rotated_at.
        ra2 = RemoteAccess(tmp)
        r.check("code persists across instances",
                ra2.code == ra.code and ra2.rotated_at == ra.rotated_at,
                (ra2.code, ra.code))

        # Corrupt file: regenerated instead of crashing.
        with open(code_path, "w", encoding="utf-8") as f:
            f.write("{not json")
        ra3 = RemoteAccess(tmp)
        r.check("corrupt remote.json regenerates a valid code",
                bool(CODE_RE.match(ra3.code)) and ra3.code != ra.code,
                ra3.code)
        with open(code_path, encoding="utf-8") as f:
            r.check("regenerated code is persisted",
                    json.load(f).get("code") == ra3.code)

        # A lowercase/raw stored code is normalized on load.
        with open(code_path, "w", encoding="utf-8") as f:
            json.dump({"code": "abcd2345", "rotated_at": 12.5}, f)
        ra4 = RemoteAccess(tmp)
        r.check("stored raw code loads formatted",
                ra4.code == "ABCD-2345" and ra4.rotated_at == 12.5,
                (ra4.code, ra4.rotated_at))

        # Sessions + scoped token lifecycle.
        token = ra4.create_session(ip="127.0.0.1")
        r.check("create_session returns a long token", len(token) >= 20,
                len(token))
        r.check("fresh session validates", ra4.validate_session(token) ==
                (True, "ok"), ra4.validate_session(token))
        r.check("active_sessions counts it", ra4.active_sessions() == 1,
                ra4.active_sessions())
        r.check("unknown token is invalid",
                ra4.validate_session("nope") == (False, "invalid"))
        r.check("missing token is reported missing",
                ra4.validate_session(None) == (False, "missing"))
        r.check("invalidate_session removes it",
                ra4.invalidate_session(token) is True
                and ra4.validate_session(token) == (False, "invalid"))
        r.check("invalidating again returns False",
                ra4.invalidate_session(token) is False)

        # Expiry.
        short = RemoteAccess(tmp, session_ttl=1)
        tok_exp = short.create_session()
        time.sleep(1.05)
        r.check("expired session is rejected as expired",
                short.validate_session(tok_exp) == (False, "expired"),
                short.validate_session(tok_exp))
        r.check("expired session is pruned from the count",
                short.active_sessions() == 0, short.active_sessions())

        # Rotation: new code persisted, every session gone.
        a = ra4.create_session()
        b = ra4.create_session()
        old_code = ra4.code
        old_rotated = ra4.rotated_at
        new_code = ra4.rotate()
        r.check("rotate returns a different valid code",
                new_code != old_code and bool(CODE_RE.match(new_code)),
                (old_code, new_code))
        r.check("rotate updates rotated_at and clears sessions",
                ra4.rotated_at >= old_rotated
                and ra4.active_sessions() == 0, ra4.active_sessions())
        r.check("rotate invalidates old sessions",
                not ra4.validate_session(a)[0]
                and not ra4.validate_session(b)[0])
        r.check("old code no longer validates",
                not ra4.validate_code(old_code))
        r.check("new code validates", ra4.validate_code(new_code))
        with open(code_path, encoding="utf-8") as f:
            r.check("rotated code is persisted",
                    json.load(f).get("code") == new_code)
        if os.name != "nt":
            r.check("remote.json is private (0600)",
                    (os.stat(code_path).st_mode & 0o077) == 0,
                    oct(os.stat(code_path).st_mode))

        # A failed atomic replace must not leave the temporary copy (which
        # holds the secret code) behind.
        with mock.patch("opendrop.security.remote.os.replace",
                        side_effect=OSError("disk full")):
            ra4.rotate()
        r.check("failed remote.json replace removes its temp file",
                not os.path.exists(code_path + ".tmp"))

        # invalidate_all.
        c = ra4.create_session()
        d = ra4.create_session()
        ra4.invalidate_all()
        r.check("invalidate_all clears every session",
                ra4.active_sessions() == 0
                and not ra4.validate_session(c)[0]
                and not ra4.validate_session(d)[0])

        # The scoped token travels in the query string: server logs must
        # mask it just like the main token (word boundary after rtoken).
        redacted = server_module._redact_secrets(
            "GET /api/remote/info?rtoken=SECRETRTOKEN123&monitor=1 HTTP/1.1")
        r.check("remote token is masked in server logs",
                "SECRETRTOKEN123" not in redacted
                and "rtoken=***" in redacted, redacted)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _upload_store_unit_tests():
    print("--- RemoteUploadStore (unit) ---\n")
    root = tempfile.mkdtemp(prefix="od_remote_store_", dir=_WORKSPACE)
    try:
        store_root = os.path.join(root, "stage")
        store = RemoteUploadStore(store_root)
        r.check("store creates its staging root",
                store.root == Path(store_root) and store.root.is_dir())

        uid = "a1b2c3d4e5f6a7b8"
        part = store.staging_path(uid)
        r.check("staging_path uses the validated id",
                part == Path(store_root) / (uid + ".part"), part)

        # prune: old abandoned slices go, fresh ones stay.
        old_part = store.staging_path("aaaaaaaaaaaaaaaa")
        new_part = store.staging_path("bbbbbbbbbbbbbbbb")
        old_part.write_bytes(b"old")
        new_part.write_bytes(b"new")
        old_stamp = time.time() - STAGING_MAX_AGE - 60
        os.utime(old_part, (old_stamp, old_stamp))
        store.prune()
        r.check("prune drops stale slices", not old_part.exists())
        r.check("prune keeps recent slices", new_part.exists())
        store.discard("bbbbbbbbbbbbbbbb")
        r.check("discard removes the slice", not new_part.exists())
        store.discard("ffffffffffffffff")  # unknown id: never raises
        r.check("discard on unknown id is a no-op", True)

        # finalize into several folders with uniquified names.
        da = Path(root) / "dest_a"
        db = Path(root) / "dest_b"
        da.mkdir()
        db.mkdir()
        (da / "report.pdf").write_bytes(b"already here")
        staging = store.staging_path(uid)
        payload = b"remote report body"
        staging.write_bytes(payload)

        written = store.finalize(uid, "report.pdf", [da, db])
        r.check("finalize copies into both folders", len(written) == 2,
                written)
        r.check("first folder gets a uniquified name",
                written[0]["name"] == "report (1).pdf"
                and written[0]["folder"] == "dest_a"
                and written[0]["size"] == len(payload), written[0])
        r.check("second folder gets the plain name",
                written[1]["name"] == "report.pdf"
                and written[1]["folder"] == "dest_b", written[1])
        r.check("existing file is never overwritten",
                (da / "report.pdf").read_bytes() == b"already here")
        r.check("copies hold the exact payload",
                (da / "report (1).pdf").read_bytes() == payload
                and (db / "report.pdf").read_bytes() == payload)
        r.check("finalize removes the staging slice", not staging.exists())

        # Missing staging raises DiskError.
        try:
            store.finalize("cccccccccccccccc", "x.bin", [da])
            r.check("finalize without a staging file raises", False)
        except DiskError:
            r.check("finalize without a staging file raises", True)

        # A failing destination still removes the staging slice.
        uid2 = "dddddddddddddddd"
        staging2 = store.staging_path(uid2)
        staging2.write_bytes(b"data")
        blocker = Path(root) / "not_a_dir"
        blocker.write_bytes(b"file")
        try:
            store.finalize(uid2, "x.bin", [blocker])
            r.check("finalize to an invalid destination raises", False)
        except DiskError:
            r.check("finalize to an invalid destination raises", True)
        r.check("failed finalize still removes staging",
                not staging2.exists())

        # cleanup removes the whole staging root.
        store.cleanup()
        r.check("cleanup removes the staging root", not Path(store_root).exists())

        # --- Owner binding, quota holds, cache and prune (audit 1.2) ---
        quota_dir = Path(root) / "quota_dir"
        quota_dir.mkdir()
        quota = QuotaTracker(quota_dir, limit_bytes=10000)
        storeq = RemoteUploadStore(os.path.join(root, "stageq"), quota=quota)
        uq = "eeeeeeeeeeeeeeee"
        rec = storeq.begin(uq, "owner-A", total=4000, copies=2)
        r.check("begin reserves the full total*copies cost",
                rec.reserved == 8000 and quota.usage() == 8000,
                (rec.reserved, quota.usage()))
        try:
            storeq.begin(uq, "owner-B", total=10, copies=1)
            r.check("another owner cannot restart an upload", False)
        except UploadAccessError:
            r.check("another owner cannot restart an upload", True)
        try:
            storeq.ensure_slice(uq, "owner-A", copies=3)
            r.check("growing copies past quota raises 507", False)
        except QuotaExceededError:
            r.check("growing copies past quota raises 507", True)
        r.check("quota refusal drops the record and releases the hold",
                quota.usage() == 0
                and storeq.completed_result(uq, "owner-A") is None)

        # Stale active uploads are pruned with their reservation.
        uq_old = "eeeeeeeeeeeeee01"
        rec_old = storeq.begin(uq_old, "owner-A", total=5000, copies=1)
        storeq.staging_path(uq_old).write_bytes(b"x" * 5000)
        rec_old.last_activity = time.time() - STAGING_MAX_AGE - 10
        storeq.prune()
        r.check("prune drops stale staging and releases its quota hold",
                quota.usage() == 0
                and not storeq.staging_path(uq_old).exists())

        # Finalize failure removes staging and releases the quota hold.
        uq_fail = "eeeeeeeeeeeeee02"
        storeq.begin(uq_fail, "owner-A", total=2000, copies=1)
        storeq.staging_path(uq_fail).write_bytes(b"y" * 2000)
        bad_dest = Path(root) / "not_a_dir_q"
        bad_dest.write_bytes(b"file")
        try:
            storeq.finish(uq_fail, "owner-A", "f.bin", [bad_dest], 2000, "h")
            r.check("finish to a bad destination raises DiskError", False)
        except DiskError:
            r.check("finish to a bad destination raises DiskError", True)
        r.check("failed finish removes staging and releases quota",
                quota.usage() == 0
                and not storeq.staging_path(uq_fail).exists()
                and storeq.completed_result(uq_fail, "owner-A") is None)

        # A multi-destination finalize that fails part-way rolls back the
        # copies it already wrote in earlier folders.
        roll_a = Path(root) / "roll_a"
        roll_a.mkdir()
        roll_b = Path(root) / "roll_b_blocked"
        roll_b.write_bytes(b"file")
        uq_roll = "eeeeeeeeeeeeee04"
        storeq.begin(uq_roll, "owner-A", total=1000, copies=2)
        storeq.staging_path(uq_roll).write_bytes(b"r" * 1000)
        try:
            storeq.finish(uq_roll, "owner-A", "roll.bin", [roll_a, roll_b],
                          1000, "h")
            r.check("multi-destination failure raises DiskError", False)
        except DiskError:
            r.check("multi-destination failure raises DiskError", True)
        r.check("failed multi-destination finish rolls back earlier copies",
                list(roll_a.iterdir()) == [] and quota.usage() == 0
                and not storeq.staging_path(uq_roll).exists(),
                ([p.name for p in roll_a.iterdir()], quota.usage()))

        # Successful finish caches the result for the owning session only.
        uq_ok = "eeeeeeeeeeeeee03"
        dq1 = Path(root) / "dq1"
        dq1.mkdir()
        storeq.begin(uq_ok, "owner-A", total=1000, copies=1)
        storeq.staging_path(uq_ok).write_bytes(b"z" * 1000)
        pres = storeq.finish(uq_ok, "owner-A", "ok.bin", [dq1], 1000, "hash")
        cached = storeq.completed_result(uq_ok, "owner-A")
        r.check("finish caches its result and releases the hold",
                pres.get("success") is True and cached == pres
                and quota.usage() == 0, (pres, cached, quota.usage()))
        try:
            storeq.completed_result(uq_ok, "owner-B")
            r.check("cached result is owner-bound", False)
        except UploadAccessError:
            r.check("cached result is owner-bound", True)
        # Idempotence must outlast a slow retry (old cache was 5 min).
        entry = storeq._completed[uq_ok]
        storeq._completed[uq_ok] = (entry[0], entry[1],
                                    time.monotonic() - 301)
        r.check("completion cache survives a retry 5 minutes later",
                storeq.completed_result(uq_ok, "owner-A") == pres)
        expired_ts = time.monotonic() - STAGING_MAX_AGE - 1
        storeq._completed[uq_ok] = (entry[0], entry[1], expired_ts)
        r.check("completion cache expires with the staging lifetime",
                storeq.completed_result(uq_ok, "owner-A") is None
                and uq_ok not in storeq._completed)
        storeq.cleanup()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _screen_unit_tests():
    print("--- Screen helpers (unit) ---\n")
    monitors = _normalize_monitors([
        {"width": "1920", "height": 1080, "primary": True},
        {"width": 2560, "height": 1440},
        {"width": None, "height": "bad"},
    ])
    r.check("monitors are numbered 1, 2, 3...",
            [m["id"] for m in monitors] == [1, 2, 3], monitors)
    r.check("monitor labels follow the numbering",
            [m["label"] for m in monitors]
            == ["Screen 1", "Screen 2", "Screen 3"])
    r.check("monitor sizes normalize",
            (monitors[0]["width"], monitors[0]["height"]) == (1920, 1080)
            and (monitors[2]["width"], monitors[2]["height"]) == (0, 0),
            monitors)
    r.check("primary flag is preserved / defaulted",
            monitors[0]["primary"] is True and monitors[1]["primary"] is False)

    # Windows stdout decoding (the capture stays in memory, base64 on stdout).
    import base64
    encoded = base64.b64encode(PNG_BYTES).decode()
    noisy = ("some PS noise\r\nOPENDROP_PNG:" + encoded[:8] + "\r\n"
             + encoded[8:] + "\r\n").encode()
    r.check("base64 stdout decodes to the PNG bytes",
            _decode_windows_png(noisy) == PNG_BYTES)
    for label, payload in [
        ("missing marker", b"no marker here"),
        ("invalid base64", b"OPENDROP_PNG: !!!not-base64!!!"),
        ("non-PNG payload", b"OPENDROP_PNG:" + base64.b64encode(b"GIF89a")),
    ]:
        try:
            _decode_windows_png(payload)
            r.check(f"decode rejects {label}", False)
        except ScreenCaptureUnavailable:
            r.check(f"decode rejects {label}", True)

    r.check("screen module has no file-writing import at capture entry",
            not hasattr(screen_module, "SHOT_DIR"))


# ------------------------------------------------------------- server tests

def _state_and_code_tests():
    print("--- Remote code state + rotation (main token only) ---\n")
    _reset_limiters()
    cfg = tempfile.mkdtemp(prefix="od_remote_cfg_", dir=_WORKSPACE)
    server, port, token = _start_server(config_dir=cfg, version="1.1.1")
    try:
        code = server.remote.code
        status, _, body = _get(port, "/api/remote/state")
        r.check("GET /api/remote/state without token = 403", status == 403,
                status)
        status, _, _ = _get(port, f"/api/remote/state?token={token}")
        r.check("GET /api/remote/state with main token = 200", status == 200,
                status)
        _, _, body = _get(port, f"/api/remote/state?token={token}")
        r.check("state returns the code", _json(body).get("code") == code,
                _json(body))

        session_token = server.sessions.create(ip=ip)
        status, _, _ = _get(port,
                            f"/api/remote/state?token={session_token}")
        r.check("state rejects a session token", status == 403, status)

        # Unlock then try to use the phone token as a main token.
        status, data = _unlock(port, code)
        rtoken = data.get("rtoken", "")
        r.check("unlock with the PC code returns an rtoken",
                status == 200 and len(rtoken) >= 20, (status, data))
        r.check("unlock answers expires_in", data.get("expires_in") == 28800,
                data)
        status, _, _ = _get(port, f"/api/remote/state?token={rtoken}")
        r.check("state rejects a remote token", status == 403, status)
        status, _, _ = _request(port, "POST",
                                f"/api/remote/rotate?token={rtoken}", b"")
        r.check("rotate rejects a remote token", status == 403, status)
        status, _, _ = _request(port, "POST",
                                f"/api/remote/rotate?token={session_token}", b"")
        r.check("rotate rejects a session token", status == 403, status)

        status, _, body = _request(port, "POST",
                                   f"/api/remote/rotate?token={token}", b"")
        rotated = _json(body)
        new_code = rotated.get("code", "")
        r.check("rotate with main token returns a new code",
                status == 200 and rotated.get("success") is True
                and new_code != code and bool(CODE_RE.match(new_code)),
                (status, rotated))
        r.check("rotate clears active sessions", rotated.get("active_sessions") == 0,
                rotated)
        r.check("old rtoken is dead after rotation",
                _get(port, f"/api/remote/info?rtoken={rtoken}")[0] == 403)
        status, _ = _unlock(port, code)
        r.check("old code can no longer unlock", status == 403, status)
        status, data = _unlock(port, new_code)
        r.check("new code unlocks", status == 200 and data.get("rtoken"),
                (status, data))
        with open(os.path.join(cfg, "remote.json"), encoding="utf-8") as f:
            persisted = json.load(f).get("code")
        save_config({"remote_destinations": []}, cfg)
        with open(os.path.join(cfg, "remote.json"), encoding="utf-8") as f:
            r.check("rotated code persists; config saves keep remote.json",
                    persisted == new_code
                    and json.load(f).get("code") == new_code)

        # The public discovery route must never expose the remote code.
        status, _, info_body = _get(port, "/api/info")
        r.check("/api/info does not leak the remote code",
                status == 200 and new_code.encode() not in info_body
                and new_code.replace("-", "").encode() not in info_body,
                info_body)
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()

    # Persistence across a full engine restart on the same config dir.
    server2, port2, token2 = _start_server(config_dir=cfg)
    try:
        _, _, body = _get(port2, f"/api/remote/state?token={token2}")
        r.check("remote code survives a server restart",
                _json(body).get("code") == new_code, _json(body))
    finally:
        server2.shutdown()
        server2.server_close()
        _reset_limiters()


def _unlock_and_isolation_tests():
    print("--- Unlock, scoped tokens, live info ---\n")
    _reset_limiters()
    server, port, token = _start_server(version="1.1.1")
    try:
        code = server.remote.code
        # Wrong codes / wrong shapes are rejected by the code endpoint.
        for label, candidate in [
            ("wrong code", "2222-2222" if code != "2222-2222" else "3333-3333"),
            ("short code", code.replace("-", "")[:7]),
            ("overlong code", code.replace("-", "") + "2"),
            ("empty code", ""),
        ]:
            limiter_remote.reset()
            status, data = _unlock(port, candidate)
            r.check(f"unlock rejects {label} (403, no token)",
                    status == 403 and not data.get("rtoken"), (status, data))

        # The scoped token is not a session or main token on any regular route.
        limiter_remote.reset()
        status, data = _unlock(port, code.replace("-", "").lower())
        rtoken = data.get("rtoken", "")
        r.check("unlock accepts the raw lowercase code",
                status == 200 and bool(rtoken), (status, data))

        for path in ("/api/files", "/api/progress", "/api/quota",
                     "/api/device/status", "/api/devices"):
            status, _, _ = _get(port, f"{path}?token={rtoken}")
            r.check(f"remote token rejected on {path} (403)", status == 403,
                    status)
        status, _, _ = _request(port, "POST", f"/api/settings?theme=dark&token={rtoken}",
                                b"")
        r.check("remote token rejected on POST /api/settings (403)",
                status == 403, status)

        # ... and regular tokens do not open the remote routes.
        session_token = server.sessions.create(ip=ip)
        for label, q in [
            ("no token", ""),
            ("main token", f"?token={token}"),
            ("main token as rtoken", f"?rtoken={token}"),
            ("session token as rtoken", f"?rtoken={session_token}"),
            ("bogus rtoken", "?rtoken=bogus"),
        ]:
            status, _, _ = _get(port, "/api/remote/info" + q)
            r.check(f"/api/remote/info rejects {label} (403)", status == 403,
                    status)

        # Live info payload.
        status, headers, body = _get(port, f"/api/remote/info?rtoken={rtoken}")
        info = _json(body)
        r.check("remote info with rtoken = 200", status == 200, status)
        r.check("remote info: no-store security headers",
                headers.get("X-Content-Type-Options") == "nosniff"
                and headers.get("X-Frame-Options") == "DENY"
                and "no-store" in headers.get("Cache-Control", ""),
                headers.get("Cache-Control"))
        for key in ("hostname", "platform", "ip", "port", "language", "theme",
                    "version", "uptime_seconds", "active_sessions",
                    "session_expires_in", "monitors", "destinations",
                    "max_destinations"):
            r.check(f"remote info has '{key}'", key in info, sorted(info))
        r.check("remote info reports the passed version",
                info.get("version") == "1.1.1", info.get("version"))
        r.check("remote info reports the connected session count",
                info.get("active_sessions") == 1, info.get("active_sessions"))
        r.check("remote info max destinations is 10",
                info.get("max_destinations") == 10 == MAX_DESTINATIONS,
                info.get("max_destinations"))
        monitors = info.get("monitors") or []
        r.check("monitors are numbered 1..n",
                bool(monitors) and [m.get("id") for m in monitors]
                == list(range(1, len(monitors) + 1)), monitors)
        r.check("monitor entries carry label, size and primary",
                all(all(k in m for k in ("id", "label", "width", "height",
                                         "primary"))
                    for m in monitors), monitors)
        dests = info.get("destinations") or []
        r.check("no configured folder: one implicit receive destination",
                len(dests) == 1 and dests[0].get("id") == -1
                and dests[0].get("available") is True
                and dests[0].get("name") == "Receive folder", dests)
        r.check("remote info never leaks the access code",
                code.encode() not in body
                and code.replace("-", "").encode() not in body
                and code.replace("-", "").lower().encode() not in body)

        # Disconnect revokes that remote session only.
        status, _, body = _request(port, "POST",
                                   f"/api/remote/disconnect?rtoken={rtoken}", b"")
        r.check("disconnect with rtoken = 200", status == 200, (status, body))
        r.check("disconnected rtoken is rejected",
                _get(port, f"/api/remote/info?rtoken={rtoken}")[0] == 403)
        _, _, body = _get(port, f"/api/remote/state?token={token}")
        r.check("disconnect clears the active session count",
                _json(body).get("active_sessions") == 0, _json(body))
        r.check("disconnect with an invalid rtoken = 403",
                _request(port, "POST",
                         f"/api/remote/disconnect?rtoken={rtoken}", b"")[0]
                == 403)
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()

    # French server: translated default destination + translated errors.
    fr_server, fr_port, _ = _start_server(language="fr")
    try:
        status, data = _unlock(fr_port, "2222-2222"
                               if fr_server.remote.code != "2222-2222"
                               else "3333-3333")
        r.check("FR: wrong unlock code is translated",
                status == 403 and data.get("error")
                == "Code d'acces distant invalide", (status, data))
        limiter_remote.reset()
        status, data = _unlock(fr_port, fr_server.remote.code)
        rtoken = data.get("rtoken", "")
        _, _, body = _get(fr_port, f"/api/remote/info?rtoken={rtoken}")
        info = _json(body)
        r.check("FR: info reports language and translated receive folder",
                info.get("language") == "fr"
                and info["destinations"][0]["name"] == "Dossier de reception",
                info.get("destinations"))
    finally:
        fr_server.shutdown()
        fr_server.server_close()
        _reset_limiters()


def _configured_destinations_tests():
    print("--- Destination folders (info + validation) ---\n")
    _reset_limiters()
    root = tempfile.mkdtemp(prefix="od_remote_dest_", dir=_WORKSPACE)
    cfg = tempfile.mkdtemp(prefix="od_remote_cfg_", dir=_WORKSPACE)
    dest_a = os.path.join(root, "alpha")
    dest_b = os.path.join(root, "beta")
    missing = os.path.join(root, "gone")
    os.makedirs(dest_a)
    os.makedirs(dest_b)
    save_config({"remote_destinations": [dest_a, dest_b, missing, dest_a,
                                         123, "  ", ""]}, cfg)
    server, port, token = _start_server(config_dir=cfg)
    try:
        status, data = _unlock(port, server.remote.code)
        rtoken = data.get("rtoken", "")
        _, _, body = _get(port, f"/api/remote/info?rtoken={rtoken}")
        info = _json(body)
        dests = info.get("destinations") or []
        r.check("configured destinations: deduped, ordered, junk ignored",
                [(d["id"], d["name"], d["available"]) for d in dests]
                == [(0, "alpha", True), (1, "beta", True), (2, "gone", False)],
                dests)
        r.check("destination entries expose name + parent only",
                all(set(d) == {"id", "name", "parent", "available"}
                    for d in dests), dests)
        r.check("remote info does not leak destination paths",
                dest_a.encode() not in body and missing.encode() not in body)

        # Bad selections are rejected before any bytes are accepted.
        for label, dest in [
            ("no folder selected", ""),
            ("implicit -1 with configured folders", "-1"),
            ("out of range", "9"),
            ("missing folder", "2"),
            ("non-numeric", "abc"),
            ("negative", "-2"),
        ]:
            limiter_upload.reset()
            status, _, body = _remote_upload(
                port, rtoken, "aa00000000000001", "blocked.txt", b"x",
                dest=dest)
            payload = _json(body)
            r.check(f"remote upload rejects {label} (400)",
                    status == 400 and payload.get("code") == 400
                    and not any(path for d in (dest_a, dest_b)
                                for path in Path(d).glob("blocked*")),
                    (status, payload))
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(cfg, ignore_errors=True)


def _remote_upload_tests():
    print("--- Remote uploads (chunked, copies, cap, cleanup) ---\n")
    _reset_limiters()
    root = tempfile.mkdtemp(prefix="od_remote_up_", dir=_WORKSPACE)
    cfg = tempfile.mkdtemp(prefix="od_remote_cfg_", dir=_WORKSPACE)
    dest_a = os.path.join(root, "docs")
    dest_b = os.path.join(root, "photos")
    os.makedirs(dest_a)
    os.makedirs(dest_b)
    save_config({"remote_destinations": [dest_a, dest_b]}, cfg)
    server, port, token = _start_server(config_dir=cfg)
    try:
        status, data = _unlock(port, server.remote.code)
        rtoken = data.get("rtoken", "")

        # No token / regular token: refused.
        inv = _request(port, "POST",
                       "/api/remote/upload?upload=aa00000000000001"
                       "&name=x.txt&offset=0&total=1&last=1&dest=0", b"")
        r.check("remote upload without rtoken = 403", inv[0] == 403, inv[0])
        limiter_upload.reset()
        no_r = _remote_upload(port, token, "aa00000000000001", "x.txt", b"x",
                              dest="0")
        r.check("remote upload with main token as rtoken = 403",
                no_r[0] == 403, no_r[0])
        limiter_upload.reset()

        # Bad upload ids.
        for bad in ("XYZ", "1234", "zzzzzzzzzzzz", "A1B2C3D4"):
            limiter_upload.reset()
            st, _, body = _remote_upload(port, rtoken, bad, "x.txt", b"x",
                                         dest="0")
            r.check(f"invalid upload id {bad!r} = 400", st == 400,
                    (st, _json(body)))
        limiter_upload.reset()
        st, _, body = _request(
            port, "POST",
            f"/api/remote/upload?rtoken={rtoken}&name=x.txt&offset=0"
            "&total=1&last=1&dest=0", b"")
        r.check("missing upload id = 400", st == 400, (st, _json(body)))
        limiter_upload.reset()

        # One send into both folders: unique names, exact bytes, hash, cleanup.
        payload = b"first remote upload payload"
        uid = "1111111122222222"
        st, _, body = _remote_upload(port, rtoken, uid, "report.txt", payload,
                                     dest="0,1")
        res = _json(body)
        r.check("multi-folder upload = 200 success",
                st == 200 and res.get("success") is True, (st, res))
        r.check("multi-folder upload returns the sha256",
                res.get("sha256") == hashlib.sha256(payload).hexdigest(),
                res.get("sha256"))
        entries = res.get("destinations") or []
        r.check("upload reports both destination copies",
                len(entries) == 2
                and {e.get("folder") for e in entries}
                == {"docs", "photos"}, entries)
        r.check("uploaded files land in both folders with the payload",
                Path(dest_a, "report.txt").read_bytes() == payload
                and Path(dest_b, "report.txt").read_bytes() == payload)
        r.check("single send names both copies report.txt",
                all(e.get("name") == "report.txt" for e in entries), entries)
        r.check("staging slice removed after finalize",
                not list(server.remote_uploads.root.glob("*.part")))

        # Second send: same name in both folders gets uniquified.
        uid2 = "1111111122222223"
        st, _, body = _remote_upload(port, rtoken, uid2, "report.txt",
                                     b"second", dest="0,1")
        res2 = _json(body)
        r.check("repeat send uniquifies both copies",
                Path(dest_a, "report (1).txt").read_bytes() == b"second"
                and Path(dest_b, "report (1).txt").read_bytes() == b"second",
                res2.get("destinations"))

        # Duplicate destination ids are collapsed.
        uid3 = "1111111122222224"
        st, _, body = _remote_upload(port, rtoken, uid3, "dupe.txt", b"d",
                                     dest="0,0,1,0")
        res3 = _json(body)
        r.check("duplicate destination ids write one copy per folder",
                st == 200 and len(res3.get("destinations") or []) == 2,
                (st, res3))

        # Unsafe path in the filename is sanitized, never escapes the folder.
        limiter_upload.reset()
        uid_safe = "1111111122222225"
        st, _, body = _remote_upload(port, rtoken, uid_safe,
                                     "../../evil.txt", b"safe", dest="0")
        res_safe = _json(body)
        r.check("path-like filename is sanitized",
                st == 200 and res_safe.get("filename") == "evil.txt"
                and Path(dest_a, "evil.txt").read_bytes() == b"safe"
                and not os.path.exists(os.path.join(dest_a, "..", "evil.txt")),
                (st, res_safe))

        # Chunked upload: two slices, nothing copied before the last one.
        limiter_upload.reset()
        full = b"chunk-one!!chunk-two!!"
        part1, part2 = full[:11], full[11:]
        uid_c = "2222222233333333"
        st, _, body = _remote_upload(port, rtoken, uid_c, "chunked.bin",
                                     part1, offset=0, total=len(full),
                                     last=0, dest="0")
        res_c1 = _json(body)
        r.check("first slice accepted with committed size",
                st == 200 and res_c1.get("success") is True
                and res_c1.get("size") == len(part1), (st, res_c1))
        r.check("first slice does not touch destination folders",
                not Path(dest_a, "chunked.bin").exists()
                and not Path(dest_b, "chunked.bin").exists())
        r.check("first slice stays in staging",
                server.remote_uploads.staging_path(uid_c).is_file())

        st, _, body = _remote_upload(port, rtoken, uid_c, "chunked.bin",
                                     part2, offset=len(part1),
                                     total=len(full), last=1, dest="0,1")
        res_c2 = _json(body)
        r.check("last slice finalizes the chunked upload",
                st == 200 and res_c2.get("success") is True
                and res_c2.get("size") == len(full), (st, res_c2))
        r.check("chunked file is exact in every selected folder",
                Path(dest_a, "chunked.bin").read_bytes() == full
                and Path(dest_b, "chunked.bin").read_bytes() == full)
        r.check("chunked staging slice is gone",
                not server.remote_uploads.staging_path(uid_c).exists())

        # Offset mismatch: 409 with the real committed size, staging survives.
        uid_m = "3333333344444444"
        limiter_upload.reset()
        st, _, body = _remote_upload(port, rtoken, uid_m, "mismatch.bin",
                                     part1, offset=0, total=len(full),
                                     last=0, dest="0")
        r.check("mismatch setup slice accepted", st == 200, st)
        st, _, body = _remote_upload(port, rtoken, uid_m, "mismatch.bin",
                                     b"zzzz", offset=len(part1) + 5,
                                     total=len(full), last=1, dest="0")
        res_m = _json(body)
        r.check("offset mismatch answers 409 with the committed size",
                st == 409 and res_m.get("success") is False
                and res_m.get("size") == len(part1), (st, res_m))
        st, _, body = _remote_upload(port, rtoken, uid_m, "mismatch.bin",
                                     part2, offset=len(part1),
                                     total=len(full), last=1, dest="0")
        r.check("resync at the committed offset finishes the upload",
                st == 200 and Path(dest_a, "mismatch.bin").read_bytes()
                == full, (st, _json(body)))

        # Total mismatch on the last slice: 409, not finalized, and the
        # send is dropped (no staging file parked for 12 h, quota released).
        uid_t = "4444444455555555"
        limiter_upload.reset()
        quota_before_t = server.quota.usage()
        st, _, body = _remote_upload(port, rtoken, uid_t, "wrongtotal.bin",
                                     full, offset=0, total=len(full) + 3,
                                     last=1, dest="0")
        res_t = _json(body)
        r.check("wrong total on last slice = 409, not copied",
                st == 409 and res_t.get("size") == len(full)
                and not Path(dest_a, "wrongtotal.bin").exists(), (st, res_t))
        r.check("wrong-total final slice drops staging and releases quota",
                not server.remote_uploads.staging_path(uid_t).exists()
                and server.quota.usage() == quota_before_t
                and server.remote_uploads.completed_result(uid_t, rtoken) is None,
                (server.quota.usage(), quota_before_t))
        server.remote_uploads.discard(uid_t)

        # Continuation without a staging file: 409 size 0.
        st, _, body = _remote_upload(port, rtoken, "5555555566666666",
                                     "nostage.bin", b"tail", offset=10,
                                     total=14, last=1, dest="0")
        res_n = _json(body)
        r.check("slice with no staging file = 409 size 0",
                st == 409 and res_n.get("size") == 0, (st, res_n))

        # Cancel removes the staging slice and leaves folders untouched.
        uid_x = "6666666677777777"
        limiter_upload.reset()
        st, _, body = _remote_upload(port, rtoken, uid_x, "cancelled.bin",
                                     part1, offset=0, total=len(full),
                                     last=0, dest="0")
        r.check("cancel setup slice accepted", st == 200, st)
        st, _, body = _remote_upload(port, rtoken, uid_x, "cancelled.bin",
                                     b"", cancel=True)
        r.check("cancel = 200 success", st == 200
                and _json(body).get("success") is True, (st, _json(body)))
        r.check("cancel removes staging",
                not server.remote_uploads.staging_path(uid_x).exists())
        r.check("cancel leaves destinations untouched",
                not Path(dest_a, "cancelled.bin").exists())
        st, _, body = _remote_upload(port, rtoken, uid_x, "cancelled.bin",
                                     part2, offset=len(part1),
                                     total=len(full), last=1, dest="0")
        r.check("continuation after cancel = 409 size 0",
                st == 409 and _json(body).get("size") == 0, (st, _json(body)))
        st, _, body = _remote_upload(port, rtoken, "7777777788888888",
                                     "x.bin", b"", cancel=True)
        r.check("cancel on an unknown upload is a harmless 200",
                st == 200, st)
        st, _, _ = _remote_upload(port, "bogus", "7777777788888888",
                                  "x.bin", b"", cancel=True)
        r.check("cancel without a valid rtoken = 403", st == 403, st)

        # Concurrent final-slice retries (audit 1.2): all answer the same
        # success and exactly one copy lands, never race.bin + race (1).bin.
        _reset_limiters()
        uid_race = "1212121234343434"
        race_payload = b"R" * 65536
        barrier = threading.Barrier(4)
        race_results = []
        race_lock = threading.Lock()

        def _send_race():
            barrier.wait()
            st_r, _, body_r = _remote_upload(
                port, rtoken, uid_race, "race.bin", race_payload,
                offset=0, total=len(race_payload), last=1, dest="0")
            with race_lock:
                race_results.append((st_r, _json(body_r)))

        race_threads = [threading.Thread(target=_send_race) for _ in range(4)]
        for th in race_threads:
            th.start()
        for th in race_threads:
            th.join(timeout=30)
        r.check("4 concurrent final slices all answer 200 success",
                len(race_results) == 4
                and all(st_r == 200 and res_r.get("success") is True
                        for st_r, res_r in race_results), race_results)
        r.check("concurrent final slices share one result",
                all(res_r.get("sha256") == hashlib.sha256(race_payload).hexdigest()
                    for _st_r, res_r in race_results),
                [res_r.get("sha256") for _st_r, res_r in race_results])
        race_copies = sorted(p.name for p in Path(dest_a).glob("race*"))
        r.check("concurrent final slices created exactly one copy",
                race_copies == ["race.bin"], race_copies)

        _reset_limiters()
        st, _, body = _remote_upload(
            port, rtoken, uid_race, "race.bin", race_payload,
            offset=0, total=len(race_payload), last=1, dest="0")
        retry_res = _json(body)
        r.check("retried final slice returns the cached result",
                st == 200 and retry_res.get("success") is True
                and retry_res.get("sha256")
                == hashlib.sha256(race_payload).hexdigest(), (st, retry_res))
        r.check("retried final slice creates no duplicate copy",
                sorted(p.name for p in Path(dest_a).glob("race*"))
                == ["race.bin"])

        # Owner isolation: a second remote session cannot cancel, continue
        # or finalize another session's upload (403, staging untouched).
        _reset_limiters()
        _st2, other = _unlock(port, server.remote.code)
        rtoken2 = other.get("rtoken", "")
        uid_own = "7878787898989898"
        own_total = len(full)
        st, _, _ = _remote_upload(port, rtoken, uid_own, "owned.bin",
                                  part1, offset=0, total=own_total,
                                  last=0, dest="0")
        r.check("owner setup slice accepted", st == 200, st)
        _reset_limiters()
        st, _, _ = _remote_upload(port, rtoken2, uid_own, "owned.bin",
                                  b"", cancel=True)
        r.check("cross-session cancel = 403", st == 403, st)
        r.check("cross-session cancel leaves staging intact",
                server.remote_uploads.staging_path(uid_own).is_file())
        _reset_limiters()
        st, _, _ = _remote_upload(port, rtoken2, uid_own, "owned.bin",
                                  part2, offset=len(part1), total=own_total,
                                  last=1, dest="0")
        r.check("cross-session continuation = 403", st == 403, st)
        _reset_limiters()
        st, _, _ = _remote_upload(port, rtoken2, uid_own, "hijack.bin",
                                  part1, offset=0, total=own_total,
                                  last=0, dest="0")
        r.check("cross-session restart of same id = 403", st == 403, st)
        r.check("cross-session attempts wrote nothing",
                not Path(dest_a, "owned.bin").exists()
                and not Path(dest_a, "hijack.bin").exists())
        _reset_limiters()
        st, _, body = _remote_upload(port, rtoken, uid_own, "owned.bin",
                                     part2, offset=len(part1),
                                     total=own_total, last=1, dest="0")
        r.check("owner finalizes its own upload after refused attempts",
                st == 200
                and Path(dest_a, "owned.bin").read_bytes() == full,
                (st, _json(body)))
        _reset_limiters()
        st, _, _ = _remote_upload(port, rtoken2, uid_own, "owned.bin",
                                  part2, offset=len(part1), total=own_total,
                                  last=1, dest="0")
        r.check("cross-session retry of completed upload = 403", st == 403, st)
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(cfg, ignore_errors=True)

    # Default implicit receive folder when nothing is configured.
    _reset_limiters()
    cfg2 = tempfile.mkdtemp(prefix="od_remote_cfg_", dir=_WORKSPACE)
    server2, port2, token2 = _start_server(config_dir=cfg2)
    try:
        status, data = _unlock(port2, server2.remote.code)
        rtoken = data.get("rtoken", "")
        unique = f"remote_default_{int(time.time() * 1000)}.txt"
        payload = b"default receive folder payload"
        st, _, body = _remote_upload(port2, rtoken, "8888888899999999",
                                     unique, payload, dest="")
        res = _json(body)
        r.check("no configured folders: empty dest uses receive folder",
                st == 200 and res.get("success") is True
                and Path(dd, unique).read_bytes() == payload, (st, res))
        if Path(dd, unique).exists():
            os.remove(Path(dd, unique))

        # An explicit -1 also means the receive folder.
        limiter_upload.reset()
        unique2 = f"remote_default_b_{int(time.time() * 1000)}.txt"
        st, _, body = _remote_upload(port2, rtoken, "99999999aaaaaaa1",
                                     unique2, payload, dest="-1")
        r.check("no configured folders: dest=-1 uses receive folder",
                st == 200 and Path(dd, unique2).read_bytes() == payload,
                (st, _json(body)))
        if Path(dd, unique2).exists():
            os.remove(Path(dd, unique2))
        limiter_upload.reset()
        st, _, body = _remote_upload(port2, rtoken, "99999999aaaaaaa2",
                                     "nope.txt", payload, dest="0")
        r.check("no configured folders: dest=0 is rejected",
                st == 400 and not Path(dd, "nope.txt").exists(),
                (st, _json(body)))
    finally:
        server2.shutdown()
        server2.server_close()
        _reset_limiters()
        shutil.rmtree(cfg2, ignore_errors=True)

    # 10-folder cap: 11 configured folders, selecting 11 is refused, 10 works.
    _reset_limiters()
    cap_root = tempfile.mkdtemp(prefix="od_remote_cap_", dir=_WORKSPACE)
    cfg3 = tempfile.mkdtemp(prefix="od_remote_cfg_", dir=_WORKSPACE)
    many = []
    for i in range(MAX_DESTINATIONS + 2):
        d = os.path.join(cap_root, f"folder{i:02d}")
        os.makedirs(d)
        many.append(d)
    save_config({"remote_destinations": many}, cfg3)
    server3, port3, token3 = _start_server(config_dir=cfg3)
    try:
        status, data = _unlock(port3, server3.remote.code)
        rtoken = data.get("rtoken", "")
        too_many = ",".join(str(i) for i in range(MAX_DESTINATIONS + 1))
        st, _, body = _remote_upload(port3, rtoken, "aaaa0000bbbb0001",
                                     "over.txt", b"x", dest=too_many)
        res = _json(body)
        r.check("selecting 11 folders is refused (400)",
                st == 400 and "10" in str(res.get("error", "")), (st, res))
        r.check("refused over-cap send copies nothing",
                not any(Path(d, "over.txt").exists() for d in many))

        limiter_upload.reset()
        at_cap = ",".join(str(i) for i in range(MAX_DESTINATIONS))
        st, _, body = _remote_upload(port3, rtoken, "aaaa0000bbbb0002",
                                     "ten.txt", b"tenfold", dest=at_cap)
        res = _json(body)
        r.check("selecting exactly 10 folders succeeds",
                st == 200 and len(res.get("destinations") or [])
                == MAX_DESTINATIONS, (st, res))
        r.check("ten-folder send wrote a copy in each folder",
                all(Path(d, "ten.txt").read_bytes() == b"tenfold"
                    for d in many[:MAX_DESTINATIONS])
                and not Path(many[MAX_DESTINATIONS], "ten.txt").exists())
    finally:
        server3.shutdown()
        server3.server_close()
        _reset_limiters()
        shutil.rmtree(cap_root, ignore_errors=True)
        shutil.rmtree(cfg3, ignore_errors=True)


def _remote_upload_quota_tests():
    print("--- Remote uploads vs global quota ---\n")
    _reset_limiters()
    root = tempfile.mkdtemp(prefix="od_remote_quota_", dir=_WORKSPACE)
    cfg = tempfile.mkdtemp(prefix="od_remote_cfg_", dir=_WORKSPACE)
    other = os.path.join(root, "other")
    os.makedirs(other)
    save_config({"remote_destinations": [dd, other]}, cfg)
    server, port, token = _start_server(config_dir=cfg,
                                        global_quota_bytes=10000)
    created = []
    try:
        status, data = _unlock(port, server.remote.code)
        rtoken = data.get("rtoken", "")

        # Above the global quota: refused before staging/finalize (507).
        over = b"x" * 12000
        st, _, body = _remote_upload(port, rtoken, "ababababcccccccc",
                                     "too_big.bin", over, dest="0")
        res = _json(body)
        r.check("remote upload over quota = 507", st == 507, (st, res))
        r.check("over-quota remote upload copies nothing",
                not Path(dd, "too_big.bin").exists()
                and not Path(other, "too_big.bin").exists())
        r.check("over-quota remote upload leaves no staging",
                not list(server.remote_uploads.root.glob("*.part")))

        # Two destination copies count twice against the quota (6000*2 >
        # 10000 even though one copy alone would fit).
        limiter_upload.reset()
        two_copies = b"y" * 6000
        st, _, body = _remote_upload(port, rtoken, "ababababcccccccd",
                                     "two.bin", two_copies, dest="0,1")
        r.check("remote upload counts every destination copy (507)",
                st == 507, (st, _json(body)))
        r.check("refused multi-copy upload copies nothing",
                not Path(dd, "two.bin").exists()
                and not Path(other, "two.bin").exists())

        # A chunked send announcing a total over quota is refused at
        # offset 0, before any byte is accepted.
        limiter_upload.reset()
        st, _, body = _remote_upload(port, rtoken, "ababababccccccce",
                                     "chunk.bin", b"z", offset=0, total=20000,
                                     last=0, dest="0")
        r.check("chunked over-quota remote upload refused at offset 0 (507)",
                st == 507, (st, _json(body)))
        r.check("refused chunked upload leaves no staging",
                not list(server.remote_uploads.root.glob("*.part")))

        # A slice cannot lie about `total` to stage more than announced:
        # the body itself is quota-checked before reading, and a slice
        # that pushes staging past total is refused and discarded.
        limiter_upload.reset()
        st, _, body = _remote_upload(port, rtoken, "ababababccccccd0",
                                     "liar_body.bin", b"q" * 12000,
                                     offset=0, total=1, last=0, dest="0")
        r.check("remote slice body above quota refused before staging (507)",
                st == 507, (st, _json(body)))
        r.check("refused slice body leaves no staging",
                not list(server.remote_uploads.root.glob("*.part")))

        limiter_upload.reset()
        quota_before_liar = server.quota.usage()
        st, _, body = _remote_upload(port, rtoken, "ababababccccccd1",
                                     "liar_total.bin", b"L" * 2000,
                                     offset=0, total=1, last=0, dest="0")
        r.check("remote slice past announced total refused (409)",
                st == 409, (st, _json(body)))
        r.check("over-total slice leaves no staging or quota hold",
                not list(server.remote_uploads.root.glob("*.part"))
                and server.quota.usage() == quota_before_liar,
                (server.quota.usage(), quota_before_liar))

        # A malformed slice must release the quota hold and remove staging.
        _reset_limiters()
        baseline = server.quota.usage()
        st, _, body = _request(
            port, "POST",
            f"/api/remote/upload?rtoken={rtoken}&upload=ababababccccccd2"
            "&name=malformed.bin&offset=0&total=5000&last=0&dest=0",
            b"garbage",
            "multipart/form-data; boundary=----NOPE")
        r.check("malformed remote slice rejected (400)", st == 400,
                (st, _json(body)))
        r.check("malformed slice releases quota hold and staging",
                server.quota.usage() == baseline
                and not list(server.remote_uploads.root.glob("*.part")),
                (server.quota.usage(), baseline))

        # Cumulative hold: a later slice selecting more folders cannot grow
        # past the quota reserved at offset 0.
        _reset_limiters()
        baseline = server.quota.usage()
        uid_grow = "cdcdcdcdcdcdcd01"
        st, _, body = _remote_upload(port, rtoken, uid_grow, "grow.bin",
                                     b"a" * 1000, offset=0, total=9000,
                                     last=0, dest="0")
        r.check("single-copy slice of a 9000-byte send fits quota",
                st == 200, (st, _json(body)))
        r.check("full send cost is reserved at offset 0",
                server.quota.usage() == baseline + 9000,
                (server.quota.usage(), baseline))
        _reset_limiters()
        st, _, body = _remote_upload(port, rtoken, uid_grow, "grow.bin",
                                     b"b" * 1000, offset=1000, total=9000,
                                     last=0, dest="0,1")
        r.check("slice growing destination copies past quota = 507",
                st == 507, (st, _json(body)))
        r.check("refused growth drops staging and releases whole hold",
                server.quota.usage() == baseline
                and not server.remote_uploads.staging_path(uid_grow).exists(),
                (server.quota.usage(), baseline))

        # Concurrent 7000-byte slices against a 10000-byte quota: only what
        # fits may reserve; the rest are 507 and leave nothing behind.
        _reset_limiters()
        baseline = server.quota.usage()
        barrier = threading.Barrier(3)
        outcomes = []
        out_lock = threading.Lock()

        def _send_quota_slice(i):
            uid = f"efefefefefef0{i:03d}"
            barrier.wait()
            try:
                st, _, _ = _remote_upload(port, rtoken, uid,
                                          f"conc{i}.bin", b"c" * 7000,
                                          offset=0, total=7000,
                                          last=0, dest="0")
            except Exception:
                st = -1
            with out_lock:
                outcomes.append((i, uid, st))

        threads = [threading.Thread(target=_send_quota_slice, args=(i,))
                   for i in range(3)]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=30)
        accepted = [o for o in outcomes if o[2] == 200]
        r.check("concurrent slices reserve only within quota",
                len(outcomes) == 3 and len(accepted) == 1
                and all(o[2] in (200, 507) for o in outcomes), outcomes)
        _reset_limiters()
        for i, uid, st in accepted:
            _remote_upload(port, rtoken, uid, f"conc{i}.bin", b"",
                           cancel=True)
        r.check("concurrent refusals leave no staging/quota hold",
                server.quota.usage() == baseline
                and not list(server.remote_uploads.root.glob("*.part")),
                (server.quota.usage(), baseline))

        # Finalize failure: staging removed and the full quota hold released.
        _reset_limiters()
        baseline = server.quota.usage()
        uid_fail = "cdcdcdcdcdcdcd02"
        st, _, _ = _remote_upload(port, rtoken, uid_fail, "fail.bin",
                                  b"x" * 2000, offset=0, total=4000,
                                  last=0, dest="0")
        r.check("finalize-failure setup slice accepted", st == 200, st)
        real_open = uploads_module.open_dest_exclusive

        def _boom(*_a, **_k):
            raise OSError("simulated finalize failure")

        uploads_module.open_dest_exclusive = _boom
        _reset_limiters()
        try:
            st, _, body = _remote_upload(port, rtoken, uid_fail, "fail.bin",
                                         b"y" * 2000, offset=2000,
                                         total=4000, last=1, dest="0")
        finally:
            uploads_module.open_dest_exclusive = real_open
        r.check("finalize failure -> 507", st == 507, (st, _json(body)))
        r.check("finalize failure removes staging and releases quota",
                not server.remote_uploads.staging_path(uid_fail).exists()
                and server.quota.usage() == baseline
                and not Path(dd, "fail.bin").exists(),
                (server.quota.usage(), baseline))

        # Still within quota: accepted and written normally.
        limiter_upload.reset()
        fits = b"ok" * 10
        st, _, body = _remote_upload(port, rtoken, "ababababcccccccf",
                                     "fits.bin", fits, dest="0")
        r.check("remote upload within quota = 200", st == 200,
                (st, _json(body)))
        r.check("within-quota remote upload lands in receive folder",
                Path(dd, "fits.bin").read_bytes() == fits)
        created.append(Path(dd, "fits.bin"))
    finally:
        for path in created:
            try:
                path.unlink()
            except OSError:
                pass
        server.shutdown()
        server.server_close()
        _reset_limiters()
        shutil.rmtree(root, ignore_errors=True)
        shutil.rmtree(cfg, ignore_errors=True)


def _screenshot_tests():
    print("--- Screenshots (scoped, mocked capture, limits) ---\n")
    _reset_limiters()
    server, port, token = _start_server()
    try:
        status, data = _unlock(port, server.remote.code)
        rtoken = data.get("rtoken", "")

        for label, path in [
            ("no token", "/api/remote/screenshot?monitor=1"),
            ("main token as rtoken", f"/api/remote/screenshot?rtoken={token}&monitor=1"),
        ]:
            st, _, _ = _request(port, "POST", path, b"")
            r.check(f"screenshot rejects {label} (403)", st == 403, st)

        st, _, body = _request(
            port, "POST",
            f"/api/remote/screenshot?rtoken={rtoken}&monitor=0", b"")
        r.check("monitor 0 = 404 Screen not found",
                st == 404 and _json(body).get("error") == "Screen not found",
                (st, _json(body)))
        st, _, body = _request(
            port, "POST",
            f"/api/remote/screenshot?rtoken={rtoken}", b"")
        r.check("missing monitor = 404", st == 404, (st, _json(body)))

        # Successful capture (capture stays mocked: no real screen needed).
        with mock.patch.object(server_module, "capture_monitor",
                               return_value=PNG_BYTES) as cap:
            st, headers, body = _request(
                port, "POST",
                f"/api/remote/screenshot?rtoken={rtoken}&monitor=2", b"")
            r.check("screenshot = 200 PNG bytes",
                    st == 200 and body == PNG_BYTES
                    and headers.get("Content-Type") == "image/png",
                    (st, headers.get("Content-Type"), len(body)))
            r.check("screenshot headers name the monitor",
                    headers.get("X-OpenDrop-Monitor") == "2"
                    and 'screen-2.png' in headers.get("Content-Disposition", "")
                    and "no-store" in headers.get("Cache-Control", ""),
                    headers)
            cap.assert_called_once_with(2)

        with mock.patch.object(server_module, "capture_monitor",
                               side_effect=ScreenNotFound()):
            st, _, body = _request(
                port, "POST",
                f"/api/remote/screenshot?rtoken={rtoken}&monitor=9", b"")
            r.check("unknown monitor = 404 Screen not found",
                    st == 404 and _json(body).get("error") == "Screen not found",
                    (st, _json(body)))

        with mock.patch.object(server_module, "capture_monitor",
                               side_effect=ScreenCaptureUnavailable("nope")):
            # The server logs the failed capture on stderr (expected).
            with contextlib.redirect_stderr(io.StringIO()):
                st, _, body = _request(
                    port, "POST",
                    f"/api/remote/screenshot?rtoken={rtoken}&monitor=1", b"")
            r.check("capture failure = 503 Screen capture unavailable",
                    st == 503
                    and _json(body).get("error") == "Screen capture unavailable",
                    (st, _json(body)))

        # Screenshot budget: 20/min per IP, 21st = 429.
        limiter_screenshot.reset()
        with mock.patch.object(server_module, "capture_monitor",
                               return_value=PNG_BYTES):
            codes = []
            limited = False
            for _ in range(22):
                st, _, _ = _request(
                    port, "POST",
                    f"/api/remote/screenshot?rtoken={rtoken}&monitor=1", b"")
                codes.append(st)
                if st == 429:
                    limited = True
                    break
            r.check("screenshot budget allows 20 then answers 429",
                    limited and codes[:20] == [200] * 20 and codes[-1] == 429,
                    codes)

        # Rotating the code kills screenshot access too.
        _request(port, "POST", f"/api/remote/rotate?token={token}", b"")
        with mock.patch.object(server_module, "capture_monitor",
                               return_value=PNG_BYTES) as cap:
            st, _, _ = _request(
                port, "POST",
                f"/api/remote/screenshot?rtoken={rtoken}&monitor=1", b"")
            r.check("screenshot with a rotated-out rtoken = 403", st == 403,
                    st)
            cap.assert_not_called()
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()


JPEGF1 = b"\xff\xd8\xff\xe0first-frame"
JPEGF2 = b"\xff\xd8\xff\xe0second-frame"


def _parse_mjpeg(body, boundary=b"opendropframe"):
    """Return [(headers, payload), ...] from a multipart MJPEG body."""
    marker = b"--" + boundary + b"\r\n"
    parts = []
    pos = 0
    while True:
        start = body.find(marker, pos)
        if start < 0:
            break
        head_end = body.find(b"\r\n\r\n", start + len(marker))
        if head_end < 0:
            break
        raw_headers = body[start + len(marker):head_end].decode("ascii", "replace")
        headers = {}
        for line in raw_headers.split("\r\n"):
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        length = int(headers.get("content-length", "0"))
        data_start = head_end + 4
        data_end = data_start + length
        parts.append((headers, body[data_start:data_end]))
        pos = data_end + 2
    return parts


def _stream_unit_tests():
    print("--- Live stream helpers (unit) ---\n")
    from PIL import Image
    image = Image.new("RGB", (120, 60), (12, 34, 56))
    try:
        full = screen_module._encode_jpeg(image, max_width=1600, quality=60)
        small = screen_module._encode_jpeg(image, max_width=60, quality=60)
    finally:
        image.close()
    r.check("_encode_jpeg emits a JPEG stream with the SOI marker",
            full.startswith(b"\xff\xd8") and full.endswith(b"\xff\xd9"),
            (len(full), full[:4]))
    try:
        dec_full = Image.open(io.BytesIO(full))
        dec_small = Image.open(io.BytesIO(small))
        dims = (dec_full.size, dec_small.size)
        dec_full.close()
        dec_small.close()
    except Exception as e:
        dims = ("decode failed", str(e))
    r.check("_encode_jpeg scales to max_width during encoding",
            dims == ((120, 60), (60, 30)), dims)

    class FakeSource:
        def __init__(self):
            self.calls = 0
            self.closed = False
            self.last_quality = None

        def capture(self, quality=0):
            self.calls += 1
            self.last_quality = quality
            return b"\xff\xd8frame" + bytes([self.calls]) + b"\xff\xd9"

        def close(self):
            self.closed = True

    source = FakeSource()
    with mock.patch.object(screen_module, "_open_frame_source",
                           return_value=source):
        frames = list(screen_module.iter_jpeg_frames(
            1, fps=1000, quality=55,
            should_stop=lambda: source.calls >= 3))
    r.check("iter_jpeg_frames yields frames until should_stop turns true",
            len(frames) == 3 and frames[0] != frames[-1], len(frames))
    r.check("iter_jpeg_frames passes quality and closes the source",
            source.calls == 3 and source.last_quality == 55
            and source.closed is True,
            (source.calls, source.last_quality, source.closed))

    source2 = FakeSource()
    with mock.patch.object(screen_module, "_open_frame_source",
                           return_value=source2):
        gen = screen_module.iter_jpeg_frames(1, fps=1000)
        next(gen)
        gen.close()
    r.check("closing the frame iterator releases the capture source",
            source2.closed is True)

    try:
        next(screen_module.iter_jpeg_frames(0))
        bad_monitor = None
    except ScreenNotFound:
        bad_monitor = "not found"
    r.check("iter_jpeg_frames rejects monitor 0 with ScreenNotFound",
            bad_monitor == "not found", bad_monitor)
    r.check("stream defaults target 60 fps",
            screen_module.STREAM_FPS == 60, screen_module.STREAM_FPS)
    r.check("recording profile streams sharper frames than preview",
            screen_module.STREAM_HQ_MAX_WIDTH
            > screen_module.STREAM_MAX_WIDTH
            and screen_module.STREAM_HQ_JPEG_QUALITY
            > screen_module.STREAM_JPEG_QUALITY,
            (screen_module.STREAM_HQ_MAX_WIDTH,
             screen_module.STREAM_HQ_JPEG_QUALITY))


def _stream_tests():
    print("--- Live screen stream (MJPEG, scoped, capped) ---\n")
    _reset_limiters()
    server, port, token = _start_server()
    try:
        status, data = _unlock(port, server.remote.code)
        rtoken = data.get("rtoken", "")

        for label, path in [
            ("no token", "/api/remote/stream?monitor=1"),
            ("main token as rtoken",
             f"/api/remote/stream?rtoken={token}&monitor=1"),
            ("bogus rtoken",
             "/api/remote/stream?rtoken=bogus&monitor=1"),
        ]:
            st, _, _ = _request(port, "GET", path)
            r.check(f"stream rejects {label} (403)", st == 403, st)

        for label, q in [("monitor 0", "monitor=0"),
                         ("missing monitor", "")]:
            st, _, body = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken}&{q}")
            r.check(f"stream {label} = 404 Screen not found",
                    st == 404
                    and _json(body).get("error") == "Screen not found",
                    (st, _json(body)))
        st, _, body = _request(
            port, "GET",
            f"/api/remote/stream?rtoken={rtoken}&monitor=-2")
        r.check("stream negative monitor shares the 400 param error",
                st == 400, (st, _json(body)))

        def finite_frames(monitor, fps=0, max_width=0, quality=0,
                          should_stop=None):
            calls["monitor"] = monitor
            calls["fps"] = fps
            calls["max_width"] = max_width
            calls["quality"] = quality
            calls["should_stop"] = should_stop
            yield JPEGF1
            yield JPEGF2

        calls = {}
        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=finite_frames):
            st, headers, body = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken}&monitor=2")
        parts = _parse_mjpeg(body)
        r.check("stream opens with 200 multipart/x-mixed-replace",
                st == 200
                and headers.get("Content-Type", "").startswith(
                    "multipart/x-mixed-replace; boundary=opendropframe"),
                (st, headers.get("Content-Type")))
        r.check("stream response is not stored/cached",
                "no-store" in headers.get("Cache-Control", "")
                and headers.get("Pragma") == "no-cache",
                (headers.get("Cache-Control"), headers.get("Pragma")))
        r.check("stream sends each captured frame as its own JPEG part",
                len(parts) == 2
                and [p[1] for p in parts] == [JPEGF1, JPEGF2]
                and all(p[0].get("content-type") == "image/jpeg"
                        for p in parts),
                [(p[0], len(p[1])) for p in parts])
        r.check("stream forwards monitor and stream pacing settings",
                calls.get("monitor") == 2
                and calls.get("fps") == screen_module.STREAM_FPS
                and calls.get("max_width") == screen_module.STREAM_MAX_WIDTH
                and calls.get("quality") == screen_module.STREAM_JPEG_QUALITY
                and callable(calls.get("should_stop")),
                calls)
        r.check("stream should_stop reflects a live session",
                calls["should_stop"]() is False,
                calls["should_stop"]())

        hq_calls = {}

        def hq_frames(monitor, fps=0, max_width=0, quality=0,
                      should_stop=None):
            hq_calls.update(monitor=monitor, fps=fps,
                            max_width=max_width, quality=quality)
            yield JPEGF1

        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=hq_frames):
            st, _, body = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken}&monitor=2&hq=1")
        r.check("stream hq=1 selects the sharper recording profile",
                st == 200 and _parse_mjpeg(body)[0][1] == JPEGF1
                and hq_calls == {
                    "monitor": 2,
                    "fps": screen_module.STREAM_FPS,
                    "max_width": screen_module.STREAM_HQ_MAX_WIDTH,
                    "quality": screen_module.STREAM_HQ_JPEG_QUALITY,
                },
                (st, hq_calls))

        # Failures on the very first frame happen BEFORE headers, so they
        # still produce normal JSON errors.
        def not_found_frames(monitor, **kwargs):
            if False:
                yield b""
            raise ScreenNotFound()

        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=not_found_frames):
            st, _, body = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken}&monitor=9")
        r.check("unknown monitor from capture = 404 Screen not found",
                st == 404
                and _json(body).get("error") == "Screen not found",
                (st, _json(body)))

        def failing_frames(monitor, **kwargs):
            if False:
                yield b""
            raise ScreenCaptureUnavailable("no display")

        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=failing_frames):
            with contextlib.redirect_stderr(io.StringIO()):
                st, _, body = _request(
                    port, "GET",
                    f"/api/remote/stream?rtoken={rtoken}&monitor=1")
        r.check("first-frame capture failure = 503 Screen capture unavailable",
                st == 503
                and _json(body).get("error") == "Screen capture unavailable",
                (st, _json(body)))

        def empty_frames(monitor, **kwargs):
            if False:
                yield b""

        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=empty_frames):
            st, _, body = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken}&monitor=1")
        r.check("empty capture iterator = 503 before headers",
                st == 503
                and _json(body).get("error") == "Screen capture unavailable",
                (st, _json(body)))

        # Generator cleanup: the capture loop is closed once the response
        # finishes or the client goes away.
        closed = {"flag": False}

        def closing_frames(monitor, **kwargs):
            try:
                yield JPEGF1
            finally:
                closed["flag"] = True

        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=closing_frames):
            st, _, _ = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken}&monitor=1")
        r.check("stream closes its frame generator on exit",
                st == 200 and closed["flag"] is True, (st, closed))

        # Rotating/revoking the remote session stops an in-flight stream
        # through the should_stop hook.
        _reset_limiters()
        status, data = _unlock(port, server.remote.code)
        rtoken2 = data.get("rtoken", "")

        def revoking_frames(monitor, should_stop=None, **kwargs):
            yield JPEGF1
            server.remote.rotate()
            if should_stop is None or not should_stop():
                yield JPEGF2

        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=revoking_frames):
            st, _, body = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken2}&monitor=1")
        parts = _parse_mjpeg(body)
        r.check("rotation mid-stream stops further frames",
                st == 200 and [p[1] for p in parts] == [JPEGF1],
                (st, [len(p[1]) for p in parts]))
        st, _, _ = _request(
            port, "GET",
            f"/api/remote/stream?rtoken={rtoken2}&monitor=1")
        r.check("stream token is rejected after rotation (403)", st == 403, st)
        r.check("no stream slots leak after rotation",
                server_module._active_streams == 0,
                server_module._active_streams)

        # One open viewer per slot: with a cap of 1 the second stream gets
        # 429 while the first is running, then works once the first ends.
        _reset_limiters()
        status, data = _unlock(port, server.remote.code)
        rtoken3 = data.get("rtoken", "")
        entered = threading.Event()
        release = threading.Event()

        def blocking_frames(monitor, **kwargs):
            entered.set()
            yield JPEGF1
            release.wait(10)
            yield JPEGF2

        result = {}

        def run_first():
            try:
                result["resp"] = _request(
                    port, "GET",
                    f"/api/remote/stream?rtoken={rtoken3}&monitor=1")
            except Exception as e:
                result["error"] = e

        old_cap = server_module.STREAM_MAX_CONCURRENT
        server_module.STREAM_MAX_CONCURRENT = 1
        first = None
        try:
            with mock.patch.object(server_module, "iter_jpeg_frames",
                                   side_effect=blocking_frames):
                first = threading.Thread(target=run_first, daemon=True)
                first.start()
                started = entered.wait(5)
                st, _, body = _request(
                    port, "GET",
                    f"/api/remote/stream?rtoken={rtoken3}&monitor=1")
                r.check("stream concurrency cap rejects an extra viewer (429)",
                        started and st == 429,
                        (started, st, _json(body)))
                release.set()
                first.join(15)
                resp = result.get("resp")
                r.check("first stream completes after the extra is refused",
                        resp is not None and resp[0] == 200
                        and [p[1] for p in _parse_mjpeg(resp[2])]
                        == [JPEGF1, JPEGF2],
                        (resp[0] if resp else None, result.get("error")))
                st, _, body = _request(
                    port, "GET",
                    f"/api/remote/stream?rtoken={rtoken3}&monitor=1")
                r.check("stream slot is released after the first ends",
                        st == 200
                        and [p[1] for p in _parse_mjpeg(body)]
                        == [JPEGF1, JPEGF2],
                        st)
        finally:
            release.set()
            server_module.STREAM_MAX_CONCURRENT = old_cap
            if first is not None and first.is_alive():
                first.join(5)
        r.check("active stream counter returns to zero",
                server_module._active_streams == 0,
                server_module._active_streams)

        # Opening streams is rate limited (12/min per IP), not per frame.
        _reset_limiters()
        limiter_stream.reset()
        codes = []
        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=finite_frames):
            for _ in range(13):
                st, _, _ = _request(
                    port, "GET",
                    f"/api/remote/stream?rtoken={rtoken3}&monitor=1")
                codes.append(st)
        r.check("stream opens: first 12 in a minute accepted, 13th is 429",
                codes[:12] == [200] * 12 and codes[12] == 429, codes)
        limiter_stream.reset()
        with mock.patch.object(server_module, "iter_jpeg_frames",
                               side_effect=finite_frames):
            st, _, _ = _request(
                port, "GET",
                f"/api/remote/stream?rtoken={rtoken3}&monitor=1")
        r.check("stream works again after the rate window resets",
                st == 200, st)
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()


def _rate_limit_tests():
    print("--- Remote unlock + upload rate limits ---\n")
    _reset_limiters()
    server, port, token = _start_server()
    try:
        limiter_remote.reset()
        statuses = []
        for _ in range(6):
            st, _ = _unlock(port, "2222-2222"
                            if server.remote.code != "2222-2222"
                            else "3333-3333")
            statuses.append(st)
        r.check("unlock: first 5 wrong codes answer 403",
                statuses[:5] == [403] * 5, statuses)
        r.check("unlock: 6th attempt in a minute answers 429",
                statuses[5] == 429, statuses)
        limiter_remote.reset()
        status, data = _unlock(port, server.remote.code)
        r.check("unlock works again after the window reset",
                status == 200 and data.get("rtoken"), (status, data))

        # New uploads keep the regular 10/min upload budget.
        limiter_upload.reset()
        limiter_general.reset()
        rtoken = data.get("rtoken", "")
        codes = []
        for i in range(11):
            st, _, _ = _remote_upload(port, rtoken, f"ab{i:014d}",
                                      f"r{i}.txt", b"x", dest="")
            codes.append(st)
        r.check("remote uploads: first 10 new sends accepted",
                codes[:10] == [200] * 10, codes)
        r.check("remote uploads: 11th new send in a minute answers 429",
                codes[10] == 429, codes)
        for i in range(11):
            p = Path(dd, f"r{i}.txt")
            if p.exists():
                p.unlink()
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()


def _config_folder_defaults_tests():
    print("--- Config folder fallback (empty saved paths) ---\\n")
    tmp = tempfile.mkdtemp(prefix="od_remote_cfgdirs_", dir=_WORKSPACE)
    try:
        cfg_path = os.path.join(tmp, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump({"download_directory": "", "share_directory": "   "}, f)
        cfg = load_config(tmp)
        r.check("empty saved download_directory falls back to a real path",
                isinstance(cfg["download_directory"], str)
                and bool(cfg["download_directory"].strip()),
                cfg["download_directory"])
        r.check("blank saved share_directory falls back to a real path",
                isinstance(cfg["share_directory"], str)
                and bool(cfg["share_directory"].strip()),
                cfg["share_directory"])
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump({"download_directory": None, "share_directory": 42}, f)
        cfg2 = load_config(tmp)
        r.check("non-string folder values fall back too",
                bool(cfg2["download_directory"])
                and bool(cfg2["share_directory"]),
                (cfg2["download_directory"], cfg2["share_directory"]))
        keep = os.path.join(tmp, "kept")
        os.makedirs(keep)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump({"download_directory": keep, "share_directory": keep}, f)
        cfg3 = load_config(tmp)
        r.check("valid saved folders are kept as-is",
                cfg3["download_directory"] == keep
                and cfg3["share_directory"] == keep,
                (cfg3["download_directory"], cfg3["share_directory"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _staging_cleanup_tests():
    print("--- Staging cleanup on engine stop ---\n")
    _reset_limiters()
    server, port, token = _start_server()
    staging_root = Path(server.remote_uploads.root)
    try:
        status, data = _unlock(port, server.remote.code)
        rtoken = data.get("rtoken", "")
        st, _, _ = _remote_upload(port, rtoken, "deadbeefdeadbeef",
                                  "partial.bin", b"partial", offset=0,
                                  total=100, last=0, dest="")
        r.check("partial upload staged", st == 200
                and any(staging_root.glob("*.part")), st)
    finally:
        server.shutdown()
        server.server_close()
        _reset_limiters()
    r.check("server_close removes the staging folder",
            not staging_root.exists())


def test_remote():
    print("--- Remote access tests ---\n")
    _remote_access_unit_tests()
    _upload_store_unit_tests()
    _screen_unit_tests()
    _stream_unit_tests()
    _state_and_code_tests()
    _unlock_and_isolation_tests()
    _configured_destinations_tests()
    _remote_upload_tests()
    _remote_upload_quota_tests()
    _screenshot_tests()
    _stream_tests()
    _rate_limit_tests()
    _config_folder_defaults_tests()
    _staging_cleanup_tests()
    return r.summary()


if __name__ == "__main__":
    sys.exit(0 if test_remote() else 1)
