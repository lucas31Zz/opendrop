"""Tests for security: tokens, path traversal, rate limiting, CORS."""
import contextlib
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import time
from unittest import mock
import urllib.request
import urllib.parse
import urllib.error
import threading

from opendrop.network.interfaces import find_available_port
from opendrop.server import multipart as multipart_mod
from opendrop.server import server as server_module
from opendrop.server.rate_limit import RateLimiter, limiter_upload
from opendrop.server.server import ThreadedHTTPServer, create_server
from opendrop.security.devices import DeviceRegistry
from opendrop.security.validation import is_safe_path, sanitize_filename
from tests.conftest import (SSL_CONTEXT, _WORKSPACE, _start_server,
                            _url, _upload, TestResult, cert_dir, dd, ip, sd,
                            urlopen)

r = TestResult()


def test_security():
    server, port, token = _start_server()

    print("--- Security tests ---\n")

    # Invalid token
    try:
        urlopen(_url(port, "/api/files", "badtoken"))
        r.check("Invalid token rejected", False, "should be 403")
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        r.check("Invalid token rejected", e.code == 403 and body.get("error") == "Invalid session token", f"{e.code} {body}")

    # Missing token
    try:
        urlopen(f"https://127.0.0.1:{port}/api/files")
        r.check("Missing token rejected", False, "should be 403")
    except urllib.error.HTTPError as e:
        r.check("Missing token rejected", e.code == 403)

    # Path traversal download
    try:
        urlopen(_url(port, "/api/download/..%2F..%2Fetc%2Fpasswd", token))
        r.check("Path traversal blocked", False, "should be 400")
    except urllib.error.HTTPError as e:
        r.check("Path traversal blocked", e.code == 400)

    # Path traversal with encoded slash
    try:
        urlopen(_url(port, "/api/download/..%2Fetc%2Fshadow", token))
        r.check("Encoded path traversal blocked", False, "should be 400")
    except urllib.error.HTTPError as e:
        r.check("Encoded path traversal blocked", e.code == 400)

    # File not found
    try:
        urlopen(_url(port, "/api/download/nonexistent.txt", token))
        r.check("File not found", False, "should be 404")
    except urllib.error.HTTPError as e:
        r.check("File not found", e.code == 404)

    # Bad upload content type
    try:
        req = urllib.request.Request(
            _url(port, "/api/upload", token),
            data=b"not multipart",
            headers={"Content-Type": "text/plain", "Content-Length": "13"},
            method="POST",
        )
        urlopen(req)
        r.check("Bad upload content type", False, "should be 400")
    except urllib.error.HTTPError as e:
        r.check("Bad upload content type", e.code == 400)

    # Valid upload
    try:
        resp = _upload(port, token, "sec.txt", b"secure")
        data = json.loads(resp.read())
        r.check("Valid upload", data.get("success"), data)
    except Exception as e:
        r.check("Valid upload", False, str(e))

    # Valid download
    try:
        resp = urlopen(_url(port, "/api/download/test.txt", token))
        r.check("Valid download", resp.read() == b"test content share")
    except Exception as e:
        r.check("Valid download", False, str(e))

    # Info endpoint
    try:
        resp = urlopen(f"https://127.0.0.1:{port}/api/info")
        r.check("Info endpoint", resp.status == 200)
    except Exception as e:
        r.check("Info endpoint", False, str(e))

    # Security headers
    try:
        resp = urlopen(f"https://127.0.0.1:{port}/api/info")
        r.check("X-Content-Type-Options", resp.headers.get("X-Content-Type-Options") == "nosniff")
        r.check("X-Frame-Options", resp.headers.get("X-Frame-Options") == "DENY")
        r.check("Cache-Control", "no-store" in resp.headers.get("Cache-Control", ""))
        csp = resp.headers.get("Content-Security-Policy", "")
        r.check("Content-Security-Policy locks script-src to self",
                "script-src 'self'" in csp and "default-src 'self'" in csp
                and "frame-ancestors 'none'" in csp, csp)
        qr_resp = urlopen(_url(port, "/qr", token))
        qr_data = qr_resp.read()
        qr_csp = qr_resp.headers.get("Content-Security-Policy", "")
        r.check("GET /qr carries the security headers",
                qr_resp.status == 200 and qr_data[:8] == b"\x89PNG\r\n\x1a\n"
                and qr_resp.headers.get("X-Content-Type-Options") == "nosniff"
                and qr_resp.headers.get("X-Frame-Options") == "DENY"
                and "no-store" in qr_resp.headers.get("Cache-Control", "")
                and "frame-ancestors 'none'" in qr_csp,
                (qr_resp.status, dict(qr_resp.headers)))
    except Exception as e:
        r.check("Security headers", False, str(e))

    # --- Malformed Content-Length: 400, never a 500 ----------------------
    try:
        conn = http.client.HTTPSConnection(ip, port, context=SSL_CONTEXT, timeout=20)
        conn.putrequest("POST", f"/api/upload?token={token}")
        conn.putheader("Content-Type", "multipart/form-data; boundary=X")
        conn.putheader("Content-Length", "12abc")
        conn.endheaders()
        resp = conn.getresponse()
        resp.read()
        conn.close()
        r.check("Malformed Content-Length rejected (400)", resp.status == 400,
                resp.status)
    except Exception as e:
        r.check("Malformed Content-Length rejected (400)", False, str(e))

    # Oversized digit strings must be 400 too, not Python's int-str limit
    # turning into a 500 (or blocking on conversion).
    try:
        conn = http.client.HTTPSConnection(ip, port, context=SSL_CONTEXT, timeout=20)
        conn.putrequest("POST", f"/api/upload?token={token}")
        conn.putheader("Content-Type", "multipart/form-data; boundary=X")
        conn.putheader("Content-Length", "9" * 30)
        conn.endheaders()
        resp = conn.getresponse()
        resp.read()
        conn.close()
        r.check("Oversized Content-Length rejected (400)", resp.status == 400,
                resp.status)
    except Exception as e:
        r.check("Oversized Content-Length rejected (400)", False, str(e))

    # Long/malformed non-negative query integers on the upload route.
    for label, qs in (
        ("long offset", "&offset=" + "9" * 30),
        ("negative offset", "&offset=-1"),
        ("long total", "&offset=0&total=" + "9" * 30),
        ("non-ascii digits", "&offset=" + urllib.parse.quote("١٢٣")),
    ):
        try:
            limiter_upload.reset()
            body = (b"--X\r\n"
                    b'Content-Disposition: form-data; name="file"; filename="x.txt"\r\n'
                    b"Content-Type: text/plain\r\n\r\nhello\r\n--X--\r\n")
            req = urllib.request.Request(
                _url(port, "/api/upload", token)
                + "&upload=deadbeef&name=" + urllib.parse.quote("paramtest.txt")
                + "&last=1" + qs,
                data=body,
                headers={"Content-Type": "multipart/form-data; boundary=X"},
                method="POST",
            )
            urlopen(req)
            r.check(f"Malformed query {label} rejected (400)", False, "accepted")
        except urllib.error.HTTPError as e:
            r.check(f"Malformed query {label} rejected (400)", e.code == 400,
                    f"{e.code} {e.read()[:100]}")
        except Exception as e:
            r.check(f"Malformed query {label} rejected (400)", False, repr(e))

    # Atomic secret/config writes use an exclusive unpredictable temp file
    # and leave nothing behind (audit 1.2).
    try:
        from opendrop.security import fileutil
        fd_dir = os.path.join(_WORKSPACE, "atomic_write_test")
        os.makedirs(fd_dir, exist_ok=True)
        fd_target = os.path.join(fd_dir, "secret.json")
        fd_planted = fd_target + ".tmp"
        with open(fd_planted, "w", encoding="utf-8") as f:
            f.write("planted")
        fileutil.atomic_write_text(fd_target, '{"a": 1}', mode=0o600)
        with open(fd_target, encoding="utf-8") as f:
            fd_read = f.read()
        with open(fd_planted, encoding="utf-8") as f:
            fd_planted_read = f.read()
        names_before_fail = sorted(os.listdir(fd_dir))
        r.check("atomic_write_text writes exact content",
                fd_read == '{"a": 1}', fd_read)
        r.check("atomic_write_text ignores pre-planted predictable .tmp",
                fd_planted_read == "planted", fd_planted_read)
        r.check("atomic_write_text leaves no temp files",
                names_before_fail == ["secret.json", "secret.json.tmp"],
                names_before_fail)
        if os.name != "nt":
            r.check("atomic_write_text applies private mode",
                    (os.stat(fd_target).st_mode & 0o077) == 0,
                    oct(os.stat(fd_target).st_mode))
        with mock.patch("opendrop.security.fileutil.os.replace",
                        side_effect=OSError("disk full")):
            try:
                fileutil.atomic_write_text(fd_target, '{"a": 2}', mode=0o600)
                raised = False
            except OSError:
                raised = True
        with open(fd_target, encoding="utf-8") as f:
            fd_after_fail = f.read()
        r.check("failed atomic replace raises and keeps old content",
                raised and fd_after_fail == '{"a": 1}', fd_after_fail)
        r.check("failed atomic replace cleans its temp file",
                sorted(os.listdir(fd_dir))
                == ["secret.json", "secret.json.tmp"], os.listdir(fd_dir))
    except Exception as e:
        r.check("Atomic write helper checks", False, repr(e))

    # --- Path validation unit tests (audit 1.2) --------------------------
    try:
        base = os.path.join(_WORKSPACE, "sharebase")
        sibling = os.path.join(_WORKSPACE, "sharebase-evil")
        os.makedirs(base, exist_ok=True)
        os.makedirs(sibling, exist_ok=True)
        r.check("is_safe_path accepts a plain child",
                is_safe_path(base, "ok.txt") is True)
        r.check("is_safe_path refuses ../ traversal",
                is_safe_path(base, "../escape.txt") is False)
        r.check("is_safe_path refuses an absolute path outside",
                is_safe_path(base, os.path.join(sibling, "x.txt")) is False)
        r.check("is_safe_path refuses a sibling prefix folder",
                is_safe_path(base, "../sharebase-evil/x.txt") is False)
        if os.name == "nt":
            upper = base.upper()
            r.check("is_safe_path: Windows case-insensitive base",
                    is_safe_path(upper, "ok.txt") is True
                    and is_safe_path(base, os.path.join(sibling, "x.txt")) is False)
        r.check("sanitize_filename strips traversal",
                sanitize_filename("../../etc/passwd") == "passwd",
                sanitize_filename("../../etc/passwd"))
        r.check("sanitize_filename neutralizes CON.txt",
                sanitize_filename("CON.txt") == "_CON.txt",
                sanitize_filename("CON.txt"))
        r.check("sanitize_filename neutralizes 'CON .txt' (trailing space)",
                sanitize_filename("CON .txt").upper() != "CON .TXT"
                and sanitize_filename("CON .txt").startswith("_"),
                sanitize_filename("CON .txt"))
        r.check("sanitize_filename maps empty/dot names to unnamed_file",
                sanitize_filename("..") == "unnamed_file",
                sanitize_filename(".."))
    except Exception as e:
        r.check("Path validation unit tests", False, repr(e))

    # --- Bounded rate-limiter map and connection cap (audit 1.2) ---------
    try:
        lim = RateLimiter(max_requests=5, window=60)
        lim.MAX_IPS = 2
        r.check("limiter accepts first two IPs", lim.allow("10.0.0.1") and lim.allow("10.0.0.2"))
        r.check("limiter refuses a new IP when full",
                lim.allow("10.0.0.3") is False and len(lim._requests) == 2,
                len(lim._requests))
        lim._requests["10.0.0.1"].clear()
        lim._requests["10.0.0.2"].clear()
        r.check("limiter prunes stale entries and accepts again",
                lim.allow("10.0.0.3") is True and len(lim._requests) == 1,
                len(lim._requests))
    except Exception as e:
        r.check("Bounded rate-limiter map", False, repr(e))

    try:
        class _DummyReq:
            def __init__(self):
                self.closed = False
            def shutdown(self, how):
                pass
            def close(self):
                self.closed = True

        bare = object.__new__(ThreadedHTTPServer)
        bare._connection_slots = threading.BoundedSemaphore(1)
        bare._connection_slots.acquire()
        dummy = _DummyReq()
        bare.process_request(dummy, ("127.0.0.1", 12345))
        r.check("over-cap connection is closed immediately",
                dummy.closed is True)
        bare._connection_slots.release()
    except Exception as e:
        r.check("Connection cap unit test", False, repr(e))

    # Static assets served without token (bootstrap of the web UI)
    for asset in ("/", "/style.css", "/app.js"):
        try:
            resp = urlopen(f"https://127.0.0.1:{port}{asset}")
            r.check(f"Asset {asset} without token", resp.status == 200)
        except Exception as e:
            r.check(f"Asset {asset} without token", False, str(e))

    # Contract consumed by web/app.js: 403 must be a JSON body, not an empty list
    try:
        urlopen(f"https://127.0.0.1:{port}/api/files")
        r.check("Missing token JSON body", False, "should be 403")
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        r.check("Missing token JSON body",
                e.code == 403 and body == {"error": "Missing session token", "code": 403},
                f"{e.code} {body}")

    # Cross-origin POST rejected with 403 JSON (previously: TypeError, no response)
    try:
        req = urllib.request.Request(
            _url(port, "/api/upload", token),
            data=b"not multipart",
            headers={
                "Content-Type": "text/plain",
                "Content-Length": "13",
                "Origin": "http://evil.example",
            },
            method="POST",
        )
        urlopen(req)
        r.check("Foreign origin rejected", False, "should be 403")
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        r.check("Foreign origin rejected",
                e.code == 403 and body.get("error") == "Origin not allowed",
                f"{e.code} {body}")
    except Exception as e:
        r.check("Foreign origin rejected", False, str(e))

    # Same-origin POST must still pass the origin check (400 = content rejected later)
    try:
        req = urllib.request.Request(
            _url(port, "/api/upload", token),
            data=b"not multipart",
            headers={
                "Content-Type": "text/plain",
                "Content-Length": "13",
                "Origin": f"https://127.0.0.1:{port}",
            },
            method="POST",
        )
        urlopen(req)
        r.check("Same origin accepted", False, "should be 400")
    except urllib.error.HTTPError as e:
        r.check("Same origin accepted", e.code == 400, f"{e.code}")
    except Exception as e:
        r.check("Same origin accepted", False, str(e))

    # Right host, wrong scheme: the server only speaks HTTPS
    try:
        req = urllib.request.Request(
            _url(port, "/api/upload", token),
            data=b"not multipart",
            headers={
                "Content-Type": "text/plain",
                "Content-Length": "13",
                "Origin": f"http://127.0.0.1:{port}",
            },
            method="POST",
        )
        urlopen(req)
        r.check("HTTP origin rejected", False, "should be 403")
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        r.check("HTTP origin rejected",
                e.code == 403 and body.get("error") == "Origin not allowed",
                f"{e.code} {body}")
    except Exception as e:
        r.check("HTTP origin rejected", False, str(e))

    # --- No fixed per-request cap: the quota is the ceiling -----
    limiter_upload.reset()

    r.check("10 GB per-request cap removed",
            not hasattr(server_module, "MAX_UPLOAD_SIZE"),
            "server_module.MAX_UPLOAD_SIZE still exists")

    # Regression: a plain small upload still succeeds on the path the
    # cap removal must not touch.
    try:
        data = json.loads(
            _upload(port, token, "sans_cap.bin", b"no fixed cap").read())
        r.check("Plain upload still succeeds", data.get("success"), data)
    except Exception as e:
        r.check("Plain upload still succeeds", False, str(e))

    # --- Incomplete body: rejected, no file, no hash ----------------------
    # HTTP case: the body stops before the final boundary.
    # Unit case: the reader hits EOF midway (connection cut during the
    # transfer). In both cases the server must return no SHA-256: a hash
    # over an incomplete file would lie.
    limiter_upload.reset()
    boundary = "----TRUNC"
    head = (f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="tronque.bin"\r\n'
            "Content-Type: text/plain\r\n\r\n").encode()
    truncated_body = head + b"X" * 4096
    try:
        conn = http.client.HTTPSConnection(ip, port, context=SSL_CONTEXT, timeout=20)
        conn.request("POST", f"/api/upload?token={token}", body=truncated_body,
                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                              "Content-Length": str(len(truncated_body))})
        resp = conn.getresponse()
        text = resp.read().decode("utf-8", "replace")
        conn.close()
        r.check("Body without final boundary rejected (400)", resp.status == 400,
                f"{resp.status} {text}")
        r.check("Incomplete body: no SHA-256 returned", "sha256" not in text,
                text[:200])
        leftovers = [f for f in os.listdir(dd) if f.startswith("tronque")]
        r.check("Incomplete body: no partial file", not leftovers, leftovers)
    except Exception as e:
        r.check("Body without final boundary rejected (400)", False, str(e))

    # Unit case: cut in the middle of the body (reader EOF)
    cut_dir = os.path.join(dd, "coupure")
    shutil.rmtree(cut_dir, ignore_errors=True)
    os.makedirs(cut_dir, exist_ok=True)
    full_body = (head + b"Y" * 2048 + b"\r\n--" + boundary.encode() + b"--\r\n")
    try:
        reader = io.BytesIO(full_body[:len(head) + 512])
        name, error, digest, _committed = multipart_mod.parse_multipart_upload(
            reader, f"multipart/form-data; boundary={boundary}",
            len(full_body), cut_dir)
        r.check("Reader cut mid-stream: error returned",
                name is None and bool(error), (name, error))
        r.check("Reader cut mid-stream: no hash returned",
                digest is None, digest)
        r.check("Reader cut mid-stream: no file",
                os.listdir(cut_dir) == [], os.listdir(cut_dir))
    except Exception as e:
        r.check("Reader cut mid-stream", False, repr(e))

    # --- Final flush failure: 507, file cleaned up, no hash ---------------
    # Simulates a full disk on the very last block: closing fails even
    # though the whole body was read. Without handling, the server would
    # answer 200 with a hash covering a file truncated on disk.
    real_fdopen = multipart_mod.os.fdopen

    class _FlakyFile:
        def __init__(self, fh):
            self._fh = fh

        def write(self, data):
            return self._fh.write(data)

        def flush(self):
            return self._fh.flush()

        def close(self):
            try:
                self._fh.close()
            finally:
                raise OSError(28, "No space left on device")

    def _patched_fdopen(fd, mode="r", *args, **kwargs):
        fh = real_fdopen(fd, mode, *args, **kwargs)
        # Destination files are opened "wb" (staging uses "w+b"/"r+b"):
        # failing their close simulates a full disk on the final flush.
        if mode == "wb":
            return _FlakyFile(fh)
        return fh

    multipart_mod.os.fdopen = _patched_fdopen
    limiter_upload.reset()
    try:
        try:
            _upload(port, token, "flush_fail.bin", b"Z" * 2048)
            r.check("Final flush failure -> 507", False, "upload accepted")
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            r.check("Final flush failure -> 507", e.code == 507, f"{e.code} {text}")
            r.check("Final flush failure: no server path in the response",
                    "flush_fail" not in text and ".bin" not in text, text)
            leftovers = [f for f in os.listdir(dd) if f.startswith("flush_fail")]
            r.check("Final flush failure: partial file deleted",
                    not leftovers, leftovers)
        except Exception as e:
            r.check("Final flush failure -> 507", False, str(e))
    finally:
        multipart_mod.os.fdopen = real_fdopen

    # --- Server logs contain neither token nor code ----------
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            urlopen(_url(port, "/qr", token))
        except Exception:
            pass
        try:
            req = urllib.request.Request(
                f"https://127.0.0.1:{port}/api/session/unlock?code=ZZZZZZ",
                data=b"", method="POST", headers={"Content-Length": "0"})
            urlopen(req)
        except Exception:
            pass
        time.sleep(0.3)
    journaux = buf.getvalue()
    r.check("Logs without token", token not in journaux, journaux[:300])
    r.check("Logs without session code", "ZZZZZZ" not in journaux,
            journaux[:300])
    r.check("Logs: token and code masked",
            "token=***" in journaux and "code=***" in journaux, journaux[:300])

    # Write impossible (invalid receive folder): 507 response and no
    # partial file left behind. This is what happens when the disk is full.
    blocker = os.path.join(os.path.dirname(dd), "dossier_bloque.txt")
    with open(blocker, "w", encoding="utf-8") as fh:
        fh.write("ce fichier occupe la place d'un dossier")
    token_disk = "testtoken_disk_" + str(int(time.time() * 1000) % 100000)
    port_disk = find_available_port(10000 + int(time.time() * 1000) % 10000)
    # Hermetic: temp config dir, never the real user config dir.
    cfg = tempfile.mkdtemp(prefix="opendrop_cfg_", dir=_WORKSPACE)
    server_disk = create_server(ip, port_disk, token_disk, blocker, sd,
                                tls_cert_dir=cert_dir,
                                devices=DeviceRegistry(cfg), config_dir=cfg)
    threading.Thread(target=server_disk.serve_forever, daemon=True).start()
    time.sleep(0.5)
    try:
        _upload(port_disk, token_disk, "disk.txt", b"data")
        r.check("Disk write error -> 507", False, "should be 507")
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        r.check("Disk write error -> 507", e.code == 507, f"{e.code} {body}")
    except Exception as e:
        r.check("Disk write error -> 507", False, str(e))
    finally:
        server_disk.shutdown()
        try:
            os.remove(blocker)
        except OSError:
            pass

    # Rate limiting (general: 120/min) - runs LAST because it pollutes the global rate limiter
    server_rl, port_rl, token_rl = _start_server()
    print("\n  Testing rate limit (120 requests)...")
    rate_limited = False
    for i in range(125):
        try:
            urlopen(_url(port_rl, "/api/files", token_rl))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                rate_limited = True
                break
    r.check("Rate limit triggered", rate_limited, "should get 429")
    server_rl.shutdown()

    server.shutdown()

    # Cleanup: exact names written by this test (never empty the folder,
    # it may contain the user's files)
    try:
        os.remove(os.path.join(dd, "sec.txt"))
    except OSError:
        pass
    for leftover in ("quota_a.bin", "quota_b.bin"):
        try:
            os.remove(os.path.join(dd, leftover))
        except OSError:
            pass

    return r.summary()


if __name__ == "__main__":
    sys.exit(0 if test_security() else 1)
