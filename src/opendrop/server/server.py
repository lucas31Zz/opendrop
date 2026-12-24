import html
import ipaddress
import json
import os
import platform
import re
import socket
import ssl
import sys
import time
import threading
from http import HTTPStatus
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn, TCPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote, quote

from opendrop.config.config import get_config_dir, load_config, save_config
from opendrop.remote.screen import (STREAM_FPS, STREAM_HQ_JPEG_QUALITY,
                                    STREAM_HQ_MAX_WIDTH, STREAM_JPEG_QUALITY,
                                    STREAM_MAX_WIDTH, ScreenCaptureUnavailable,
                                    ScreenNotFound, capture_monitor,
                                    iter_jpeg_frames, list_monitors)
from opendrop.remote.uploads import (MAX_DESTINATIONS, RemoteUploadStore,
                                     UploadAccessError)
from opendrop.security.devices import DeviceRegistry
from opendrop.security.remote import RemoteAccess
from opendrop.security.tokens import validate_token
from opendrop.security.validation import is_safe_path, sanitize_filename
from opendrop.network.interfaces import _port_is_free
from opendrop.security.tls_cert import ensure_ca, ensure_certificate
from opendrop.i18n import t, normalize_lang
from opendrop.qr.generator import generate_qr_png
from opendrop.server.multipart import (parse_multipart_upload, open_dest_exclusive,
                                       sha256_file, CHUNK_SIZE)
from opendrop.server.quota import QuotaTracker
from opendrop.server.rate_limit import (limiter_general, limiter_upload, limiter_download,
                                        limiter_session, limiter_part,
                                        limiter_remote, limiter_screenshot,
                                        limiter_stream)
from opendrop.server.session import SessionManager
from opendrop.themes import DEFAULT_THEME, normalize_theme
from opendrop.server.errors import (
    OpenDropError, TokenInvalidError, TokenExpiredError, OriginForbiddenError,
    RateLimitError,
    MultipartParseError, FilenameInvalidError, FilenameUnsafeError,
    FileDeletedError, DownloadError, DiskError,
    RemoteCodeInvalidError, RemoteSessionError, RemoteDestinationError,
    RemoteTooManyDestinationsError, ScreenNotFoundError,
    ScreenUnavailableError, DeviceLimitError,
    format_error_response, log_error,
)

WEB_DIR = Path(__file__).resolve().parent.parent.parent.parent / "web"

# Live screen stream: one capture loop per open viewer. Each loop holds a
# capture thread and GDI handles, so only a few may run at once, and a
# viewer is closed after STREAM_MAX_SECONDS so a forgotten phone tab cannot
# pin the CPU forever. Writes use a shorter timeout than regular requests
# so a phone that vanished frees its loop quickly.
STREAM_MAX_CONCURRENT = 4
STREAM_MAX_SECONDS = 30 * 60
STREAM_WRITE_TIMEOUT = 12.0
STREAM_BOUNDARY = "opendropframe"
_stream_lock = threading.Lock()
_active_streams = 0

# HTTPS only: no HTTP fallback (getUserMedia requires it, and the LAN
# traffic must stay encrypted).
SCHEME = "https"

# An upload rejected before reading (quota) leaves the client still
# writing: we absorb a chunk of the body before answering, otherwise the
# connection drops mid-write and the client loses the error message.
# One 128 MiB upload slice plus its multipart framing: the drain must be
# able to absorb a whole slice, otherwise a rejected full-size slice still
# has unread bytes at close and the kernel's reset can eat the response
# the client is waiting for (the resync 409, the quota 507). The time
# bound below stays the real ceiling for slow links.
MAX_DRAIN_BYTES = 129 * 1024 * 1024
MAX_DRAIN_SECONDS = 2.0

# "Normal" socket noise: a phone probing the port, a client closing during
# the TLS handshake, etc. Not worth a Python traceback.
_TLS_NOISE = (ssl.SSLError, ConnectionResetError, ConnectionAbortedError,
              BrokenPipeError, TimeoutError)

# Handshake budget. The handshake runs in the worker thread (see
# OpenDropHandler.setup), never in accept(): a client that connects and then
# stops talking - a browser pre-connect abandoned when the phone locks, a
# Wi-Fi drop in the middle of the ClientHello - must not park the accept
# loop, otherwise nobody gets an answer and the phone sits on a black page.
TLS_HANDSHAKE_TIMEOUT = 10.0

# Idle budget for an established connection. Long enough for a screen-off
# hiccup during an upload, short enough to release a dead client quickly.
REQUEST_TIMEOUT = 30.0
# Idle window while an upload BODY is being read. A multi-gigabyte body
# takes minutes: the short REQUEST_TIMEOUT reaps dead small requests, but
# any real network gap mid-transfer (Wi-Fi hiccup, browser Blob pacing)
# would otherwise abort a big upload ("Cannot read the uploaded file").
# 120 s rides out realistic stalls while still reaping abandoned clients.
UPLOAD_IDLE_TIMEOUT = 120.0


class PortInUseError(RuntimeError):
    """The port is already taken (often by an older OpenDrop server)."""


def _probe_listener(port: int) -> str | None:
    """'opendrop', 'other' or None (port free).

    Fast path: when no process holds the port, a plain local bind says so
    without any connection (connecting to a free port can wait for the
    whole timeout before failing). The TLS handshake is only attempted
    when the port is actually taken.
    """
    if _port_is_free(port):
        return None
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5) as raw:
            try:
                context = ssl._create_unverified_context()
                with context.wrap_socket(raw, server_hostname="127.0.0.1") as tls:
                    tls.sendall(b"GET /api/info HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                                b"Connection: close\r\n\r\n")
                    # The reply arrives in pieces: headers can show up
                    # without the body, so read until the marker or until
                    # the connection stops (bounded by the timeout).
                    data = b""
                    deadline = time.monotonic() + 1.0
                    while time.monotonic() < deadline:
                        chunk = tls.recv(2048)
                        if not chunk:
                            break
                        data += chunk
                        if b'"port"' in data:
                            return "opendrop"
            except (ssl.SSLError, OSError, socket.timeout):
                return "other"
            return "opendrop" if b'"port"' in data else "other"
    except OSError:
        return "other"


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    # A cold page load opens ~5 connections at once (document, css, js,
    # /api/info, /api/quota) while the desktop polls every 2 s: the default
    # backlog of 5 drops SYNs and the browser retries on a blank page.
    request_queue_size = 128
    # One thread per connection is cheap but not free: a LAN peer opening
    # thousands of sockets (each parked in the TLS handshake for up to
    # TLS_HANDSHAKE_TIMEOUT) used to spawn an unbounded number of threads.
    # The semaphore bounds the worker count; over-budget connections are
    # closed immediately instead of being accepted.
    MAX_CONCURRENT_CONNECTIONS = 96

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._connection_slots = threading.BoundedSemaphore(
            self.MAX_CONCURRENT_CONNECTIONS)

    def process_request(self, request, client_address):
        if not self._connection_slots.acquire(blocking=False):
            try:
                self.shutdown_request(request)
            except OSError:
                pass
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._connection_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._connection_slots.release()

    def server_bind(self):
        # HTTPServer.server_bind resolves the FQDN (reverse DNS): on some
        # machines that wait exceeds a second on every server start. The
        # local host name is enough; it is only used in error pages.
        TCPServer.server_bind(self)
        self.server_name = socket.gethostname()
        self.server_port = self.server_address[1]

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], _TLS_NOISE):
            return
        super().handle_error(request, client_address)

    def server_close(self):
        # Partial remote uploads live in a temporary folder: never leave
        # them behind when the engine stops.
        store = getattr(self, "remote_uploads", None)
        if store is not None:
            store.cleanup()
        super().server_close()

transfer_state = {
    "active": False,
    "filename": "",
    "size": 0,
    "received": 0,
    "done": False,
    "error": None,
    "started_at": 0,
    "upload_id": None,
}

transfer_lock = threading.Lock()

# Short-lived completion records, keyed by upload id. After the final
# rename the staging file is gone, so a retry of the last slice (its 200
# lost in flight) would otherwise answer 409 "size 0" and make the client
# restart a multi-gigabyte send from zero - paying twice and dropping a
# duplicate file next to the first one. Kept for the whole staging
# lifetime (12 h), bounded by count; a miss simply falls back to the 409
# resync, so this only removes a double cost, it never carries
# correctness on its own.
COMPLETED_TTL = 12 * 60 * 60.0
COMPLETED_MAX = 1024
completed_uploads = {}    # upload_id -> (filename, size, sha256, monotonic ts)


def _completed_record(upload_id: str, filename: str, size: int, digest: str) -> None:
    """Remember a finished send (call before the success response is sent)."""
    now = time.monotonic()
    with transfer_lock:
        for k in [k for k, v in completed_uploads.items()
                  if now - v[3] > COMPLETED_TTL]:
            completed_uploads.pop(k, None)
        while len(completed_uploads) >= COMPLETED_MAX:
            oldest = min(completed_uploads, key=lambda k: completed_uploads[k][3])
            completed_uploads.pop(oldest, None)
        completed_uploads[upload_id] = (filename, size, digest, now)


def _completed_lookup(upload_id: str):
    """Fresh completion record for this send, or None."""
    with transfer_lock:
        rec = completed_uploads.get(upload_id)
        if rec is None:
            return None
        if time.monotonic() - rec[3] > COMPLETED_TTL:
            completed_uploads.pop(upload_id, None)
            return None
        return rec


def _log_received(safe_name: str, file_size: int, dest: Path) -> None:
    """Print the 'File received' line, falling back to ASCII on encodable names."""
    try:
        print(f"[OpenDrop] File received: {safe_name} ({file_size} bytes) -> {dest}", flush=True)
    except UnicodeEncodeError:
        name_ascii = safe_name.encode("ascii", errors="replace").decode("ascii")
        dest_ascii = str(dest).encode("ascii", errors="replace").decode("ascii")
        print(f"[OpenDrop] File received: {name_ascii} ({file_size} bytes) -> {dest_ascii}", flush=True)


def _is_trusted_proxy_peer(peer: str) -> bool:
    """True when the TCP peer is a local (loopback) reverse proxy.

    X-Forwarded-For is only honored when trust_proxy is enabled AND the
    connection itself comes from loopback (including IPv4-mapped IPv6):
    accepting the header from an arbitrary LAN peer would let every client
    pick its own rate-limit bucket and registry key.
    """
    if not isinstance(peer, str) or not peer:
        return False
    try:
        addr = ipaddress.ip_address(peer)
        if addr.is_loopback:
            return True
        mapped = getattr(addr, "ipv4_mapped", None)
        return bool(mapped is not None and mapped.is_loopback)
    except ValueError:
        return False


def _parse_forwarded_ip(value: str | None) -> str | None:
    """Rightmost X-Forwarded-For entry (the one the trusted proxy added).

    Must be a real IP literal: arbitrary strings would become
    registry/tombstone keys and bypass the per-IP rate-limit buckets.
    """
    if not value:
        return None
    last = value.rsplit(",", 1)[-1].strip()
    try:
        return str(ipaddress.ip_address(last))
    except ValueError:
        return None


MAX_QUERY_INT_DIGITS = 18


def _parse_nonneg_int(raw: str, label: str) -> int:
    """Strict non-negative integer: ASCII digits only, bounded length.

    ``int()`` on an attacker-controlled multi-thousand-digit string raises
    ValueError (Python's int-str digit limit), turning a malformed request
    into a 500. Rejecting the shape and length up-front keeps it a 400.
    """
    if (not raw or len(raw) > MAX_QUERY_INT_DIGITS or not raw.isascii()
            or not raw.isdecimal()):
        raise MultipartParseError(label)
    return int(raw)


def _int_param(query: dict, key: str, default: int) -> int:
    """One non-negative integer query param; malformed or negative is a 400."""
    raw = query.get(key, [""])[0]
    if raw == "":
        return default
    return _parse_nonneg_int(raw, "Invalid upload parameter")


def _content_length(headers) -> int:
    """Strict Content-Length parse: malformed is a 400, never a 500.

    `int()` on an attacker-controlled header used to raise ValueError,
    which the generic handler turned into an internal error. Only ASCII
    digits are accepted (no sign, spaces or duplicated values), and the
    digit count is bounded so Python's int-str conversion limit can never
    throw either.
    """
    raw = headers.get("Content-Length")
    if raw is None:
        return 0
    raw = raw.strip()
    if not raw:
        return 0
    if (len(raw) > MAX_QUERY_INT_DIGITS or not raw.isascii()
            or not raw.isdecimal()):
        raise MultipartParseError("Invalid Content-Length")
    try:
        return int(raw)
    except ValueError:
        raise MultipartParseError("Invalid Content-Length") from None


def _content_disposition(filename: str) -> str:
    """Content-Disposition header for an arbitrary name.

    The raw name would be latin-1 encoded (exception on non-ASCII names)
    and would accept a CRLF (header injection): a clean ASCII fallback for
    old clients, RFC 5987 for UTF-8.
    """
    ascii_fallback = "".join(
        c if 32 <= ord(c) < 127 and c not in '"' else "_" for c in filename)
    if not ascii_fallback.strip(" ."):
        ascii_fallback = "download"
    return (f'attachment; filename="{ascii_fallback}"; '
            f"filename*=UTF-8''{quote(filename)}")


def _parse_range(header: str | None, size: int) -> tuple[int, int] | str:
    """Single-range parser for the Range header of a size-byte file.

    Returns an inclusive (start, end) pair for a usable `bytes=a-b`,
    `bytes=a-` or `bytes=-n` request; "ignore" when the request must fall
    back to a plain 200 (absent header, wrong unit, malformed syntax,
    multi-range, or a-b with a > b - an invalid byte-range-spec; RFC 9110
    lets a server ignore a Range it does not want); "unsatisfiable" for a
    range no byte of the file can satisfy (a 416: start at or past the
    end, suffix -0, and ANY range at all on a 0-byte file).

    RFC 9110 clamping: a last-byte-pos at or past the end of the file
    clamps to size-1, and a suffix >= size covers the whole file.

    Never raises: a malformed header is "ignore" (including the
    int-str digit limit hit by absurdly long numbers - Python ints are
    arbitrary precision and no allocation depends on the parsed values).
    """
    if not header:
        return "ignore"
    unit, sep, spec = header.partition("=")
    if not sep or unit.strip().lower() != "bytes":
        return "ignore"
    if "," in spec:
        # Multi-range (multipart/byteranges) is out of scope: plain 200.
        return "ignore"
    first, dash, last = spec.strip().partition("-")
    if not dash:
        return "ignore"
    first, last = first.strip(), last.strip()
    try:
        if first == "":
            # Suffix form: the last N bytes; -0 satisfies nothing.
            if not last.isascii() or not last.isdecimal():
                return "ignore"
            suffix = int(last)
            if suffix <= 0:
                return "unsatisfiable"
            if size == 0:
                return "unsatisfiable"
            if suffix >= size:
                return (0, size - 1)
            return (size - suffix, size - 1)
        if not first.isascii() or not first.isdecimal():
            return "ignore"
        start = int(first)
        if size == 0 or start >= size:
            return "unsatisfiable"
        if last == "":
            return (start, size - 1)
        if not last.isascii() or not last.isdecimal():
            return "ignore"
        end = int(last)
        if end < start:
            return "ignore"
        if end >= size:
            end = size - 1
        return (start, end)
    except ValueError:
        return "ignore"


# The token, the remote (rtoken), the backup code and the device (pairing)
# token travel in the query string, and the request line is printed by
# BaseHTTPRequestHandler: without this filter, a simple log redirection
# would put the secrets on disk. The device token is long-lived (it
# survives until rotation), so leaking it in a log file matters even more
# than a session token; rtoken is matched before token because the
# alternation is anchored by the leading word boundary.
_SENSITIVE_QUERY = re.compile(r"(?i)\b(rtoken|token|code|device)=[^&\s\"']+")


def _redact_secrets(message: str) -> str:
    return _SENSITIVE_QUERY.sub(lambda m: f"{m.group(1)}=***", message)


class OpenDropHandler(BaseHTTPRequestHandler):
    server_version = "OpenDrop"
    # Do not expose the Python version: the server identifier must not
    # help target a known CVE in the interpreter.
    sys_version = ""

    def __init__(self, *args, token: str = "", download_dir: str = "", share_dir: str = "",
                 sessions: SessionManager | None = None,
                 devices: DeviceRegistry | None = None, **kwargs):
        self._token = token
        self._download_dir = download_dir
        self._share_dir = share_dir
        self._sessions = sessions
        self._devices = devices
        super().__init__(*args, **kwargs)

    def send_error(self, code, message=None, explain=None):
        # BaseHTTPRequestHandler answers in HTML without security headers
        # and with internal details: short page, escaped, same headers as
        # the rest, no technical explanation.
        try:
            try:
                reason = message or HTTPStatus(code).phrase
            except ValueError:
                reason = message or "Error"
            body = (
                "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
                f"<title>{html.escape(f'{code} {reason}')}</title></head>"
                f"<body><h1>{code}</h1><p>{html.escape(str(reason))}</p>"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(code, message)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.end_headers()
            if getattr(self, "command", None) != "HEAD":
                self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, format, *args):
        try:
            line = format % args
        except Exception:
            line = repr(args)
        line = _redact_secrets(line)
        try:
            print(f"[OpenDrop] {self.address_string()} - {line}")
        except UnicodeEncodeError:
            safe = line.encode("ascii", errors="replace").decode("ascii")
            print(f"[OpenDrop] {self.address_string()} - {safe}")

    def setup(self):
        # TLS is terminated here, inside the worker thread. Wrapping the
        # listening socket instead would run the handshake inside accept()
        # (ssl.SSLSocket.accept), i.e. in the single serve_forever thread:
        # one client frozen mid-handshake would then freeze the whole
        # server for everyone. The handshake is bounded so a silent client
        # only costs this thread, never the accept loop.
        context = getattr(self.server, "ssl_context", None)
        if context is not None and not isinstance(self.request, ssl.SSLSocket):
            self.request.settimeout(TLS_HANDSHAKE_TIMEOUT)
            # wrap_socket detaches the raw socket and hands the descriptor
            # to the SSLSocket. The handshake is run by hand so a failure
            # still leaves us holding an object we can close, instead of
            # waiting for the garbage collector to notice an orphan.
            tls = context.wrap_socket(self.request, server_side=True,
                                      do_handshake_on_connect=False)
            try:
                tls.do_handshake()
            except BaseException:
                try:
                    tls.close()
                except OSError:
                    pass
                raise
            self.request = tls
            self.request.settimeout(REQUEST_TIMEOUT)
        super().setup()

    def finish(self):
        try:
            # The response is already on the wire (wbufsize is 0). Closing
            # while the request body is still queued makes the kernel reset
            # the connection and the client loses that response, so absorb
            # whatever the handler never read - this is the last chance.
            # It must happen before super().finish() closes self.rfile.
            self._drain_left_body()
            super().finish()
        finally:
            # shutdown_request() only ever sees the detached raw socket
            # (fd already transferred above), so the SSLSocket would be
            # closed by the garbage collector at an arbitrary moment -
            # after the response may have been lost. Release it here.
            sock = self.request
            if isinstance(sock, ssl.SSLSocket):
                try:
                    sock.close()
                except OSError:
                    pass

    def handle(self):
        self.connection.settimeout(REQUEST_TIMEOUT)
        self.close_connection = True
        self.handle_one_request()

    def _get_client_ip(self) -> str:
        # X-Forwarded-For is only honored behind a trusted proxy
        # (trust_proxy) AND when the TCP connection itself comes from that
        # local proxy (loopback / this host's address). Otherwise any LAN
        # client could invent IPs and bypass the rate limiting. The
        # forwarded value must be a real IP literal: arbitrary strings
        # would become registry/tombstone keys.
        peer = self.client_address[0]
        if getattr(self.server, "trust_proxy", False) and \
                _is_trusted_proxy_peer(peer):
            forwarded = _parse_forwarded_ip(
                self.headers.get("X-Forwarded-For"))
            if forwarded:
                return forwarded
        return peer

    def _check_origin(self) -> None:
        origin = self.headers.get("Origin")
        if not origin:
            return
        scheme = getattr(self.server, "scheme", SCHEME)
        allowed = f"{scheme}://{self.server.local_ip}:{self.server.port}"
        allowed_local = f"{scheme}://127.0.0.1:{self.server.port}"
        if origin != allowed and origin != allowed_local:
            raise OriginForbiddenError()

    def _check_device_token(self, query: dict, ip: str) -> bool:
        """True when the request proves the current pairing token.

        A registered IP alone is NOT authentication: DHCP leases move
        between devices (and an attacker can reuse a stale lease), so the
        bare source address must never stand in for a secret. The
        long-lived device token - stored by a paired browser and sent as
        ``device=`` on every request - is the credential; a valid one
        heals this IP. Tombstoned (dissociated) identities stay refused
        until an explicit re-pair or a token reset.
        """
        device = query.get("device", [None])[0]
        if not device or not self._devices:
            return False
        if not validate_token(device, self._devices.token):
            return False
        did = query.get("did", [""])[0]
        if self._devices.is_revoked(ip, did):
            return False
        was_registered = self._devices.is_registered(ip)
        # A device token proves an *existing* pairing (including a DHCP move
        # with the same identity), never a brand-new identity. After a
        # Disconnect, a browser holding the old token must not self-heal by
        # changing its did or its IP: only a real re-pair (desktop-opened
        # pairing window) or a reset may register it again. The pristine
        # empty registry keeps the initial first-boot pairing flow working.
        if not was_registered:
            if self._devices.known_did(did):
                pass  # moved IP for a known device: heal below
            elif self._devices.is_pristine():
                pass  # first device of a fresh registry
            else:
                return False
        # ua/did passed explicitly: register() with the defaults would
        # wipe them on an existing record. It only writes devices.json
        # when something actually changed. A full registry refuses the
        # heal instead of silently evicting another paired device.
        if not self._devices.register(ip,
                                      ua=self.headers.get("User-Agent", ""),
                                      did=did):
            return False
        if not was_registered:
            print(f"[OpenDrop] Device healed: {ip}", flush=True)
        return True

    def _check_token(self, query: dict, ip: str) -> str:
        """Authenticate a regular route; returns the credential kind.

        "device": the long-lived pairing token was proven.
        "main":   the desktop/QR main token (a session that is still valid).
        "session": a short-lived session token (pairing or code unlock).
        """
        # 1) Paired-device credential first: a paired page keeps working
        #    (and heals a moved IP) after its short-lived session token
        #    expires or the desktop rotates it.
        if self._check_device_token(query, ip):
            return "device"
        # 2) Session / main token. A registered IP without a credential
        #    is deliberately refused now (see _check_device_token).
        t = query.get("token", [None])[0]
        if not t:
            raise TokenInvalidError("Missing session token")
        if self._sessions:
            valid, reason = self._sessions.validate(t)
            if not valid:
                if reason == "expired":
                    raise TokenExpiredError()
                raise TokenInvalidError()
            return "main" if validate_token(t, self._token) else "session"
        if not validate_token(t, self._token):
            raise TokenInvalidError()
        return "main"

    def _require_main_token(self, query: dict) -> None:
        # Device management (desktop UI only): the main/QR token, never
        # a session token issued to a paired device.
        if not validate_token(query.get("token", [""])[0], self._token):
            raise TokenInvalidError()

    def _require_remote(self, query: dict) -> str:
        """Validate the scoped token a phone got by entering the code.

        Remote tokens are deliberately NOT accepted by _check_token (they
        are not session tokens and not the main token), so a leaked remote
        token can only reach the remote routes.
        """
        remote = getattr(self.server, "remote", None)
        token = query.get("rtoken", [""])[0]
        valid, _reason = remote.validate_session(token) if remote else (False, "invalid")
        if not valid:
            raise RemoteSessionError()
        return token

    def _send_bytes(self, data: bytes, content_type: str,
                    headers: dict | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        # The phone UI is plain local HTML/CSS/JS: no inline script, no
        # remote origin, no framing. Inline STYLE stays allowed because
        # the page toggles visibility with style attributes; images/video
        # need data:/blob: (QR previews, screenshots, MediaRecorder).
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; media-src 'self' blob:; "
            "connect-src 'self'; object-src 'none'; base-uri 'self'; "
            "form-action 'self'; frame-ancestors 'none'")

    def _send_error_json(self, exc: OpenDropError) -> None:
        lang = getattr(self.server, "language", "en")
        self._send_json(format_error_response(exc, lang), exc.status)

    def _send_file(self, path: Path, content_type: str,
                   disposition: str | None = None) -> None:
        if not path.exists():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        if disposition:
            # e.g. the CA download: attachment, so every OS offers its
            # own "install certificate" flow instead of rendering PEM.
            self.send_header("Content-Disposition", disposition)
        self.send_header("Content-Length", str(len(data)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, path: Path) -> None:
        if not path.exists():
            self.send_error(404)
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        ip = self._get_client_ip()
        lang = getattr(self.server, "language", "en")

        try:
            self._check_origin()
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path == "/":
                self._send_html(WEB_DIR / "index.html")
            elif path == "/style.css":
                self._send_file(WEB_DIR / "style.css", "text/css")
            elif path == "/app.js":
                self._send_file(WEB_DIR / "app.js", "application/javascript")
            elif path == "/zip.js":
                # ZIP writer (folders on the Send tab, multi-download):
                # part of the static bundle, no third-party code.
                self._send_file(WEB_DIR / "zip.js", "application/javascript")
            elif path == "/jsqr.min.js":
                # QR decoder for browsers without BarcodeDetector (Safari
                # on iPhone, Firefox): fetched on demand by the scanner.
                self._send_file(WEB_DIR / "jsqr.min.js", "application/javascript")
            elif path == "/manifest.webmanifest":
                # PWA manifest: parsed by the browser, never by us.
                self._send_file(WEB_DIR / "manifest.webmanifest",
                                "application/manifest+json")
            elif path == "/sw.js":
                # Service worker: network-first shell, cache only as the
                # offline fallback (web/sw.js) - never stale by design.
                self._send_file(WEB_DIR / "sw.js", "application/javascript")
            elif path == "/icons/icon-192.png":
                # Icon routes are ONE LITERAL BRANCH PER FILE - only a
                # hardcoded name ever reaches _send_file (no
                # request-derived text joins into the path), and any
                # other /icons/... path falls through to the 404 below:
                # there is no static-file handler and no traversal
                # surface at all.
                self._send_file(WEB_DIR / "icons/icon-192.png", "image/png")
            elif path == "/icons/icon-512.png":
                self._send_file(WEB_DIR / "icons/icon-512.png", "image/png")
            elif path == "/icons/icon-maskable-512.png":
                self._send_file(WEB_DIR / "icons/icon-maskable-512.png",
                                "image/png")
            elif path == "/favicon.ico":
                self._send_file(WEB_DIR / "favicon.ico", "image/x-icon")
            elif path == "/ca.crt":
                # The local CA certificate: public on purpose (no
                # token) - it is the trust anchor a device installs
                # once (Settings > Security), and it holds no secret.
                # Served as an attachment: the browser downloads the
                # file and the OS installer takes over from there.
                ca_path = getattr(self.server, "ca_path", None)
                if ca_path is None or not Path(ca_path).is_file():
                    self.send_error(404)
                else:
                    self._send_file(
                        Path(ca_path), "application/x-x509-ca-cert",
                        disposition='attachment; filename="OpenDrop-ca.crt"')
            elif path == "/qr":
                self._route_qr(query, ip)
            elif path.startswith("/api/"):
                if not limiter_general.allow(ip):
                    raise RateLimitError()
                if path == "/api/progress":
                    self._route_progress(query, ip)
                elif path == "/api/info":
                    self._route_info(query, ip)
                elif path == "/api/remote/info":
                    self._route_remote_info(query, ip)
                elif path == "/api/remote/stream":
                    self._route_remote_stream(query, ip)
                elif path == "/api/remote/state":
                    self._route_remote_state(query, ip)
                elif path == "/api/files":
                    self._route_files(query, ip)
                elif path == "/api/quota":
                    self._route_quota(query, ip)
                elif path == "/api/device/status":
                    self._route_device_status(query, ip)
                elif path == "/api/devices":
                    self._route_devices(query, ip)
                elif path.startswith("/api/download/"):
                    self._route_download(query, path, ip)
                else:
                    self._send_json({"error": t("Unknown route", lang), "code": 404}, 404)
            else:
                self.send_error(404)
        except OpenDropError as e:
            self._send_error_json(e)
        except ConnectionResetError:
            pass
        except BrokenPipeError:
            pass
        except ssl.SSLError:
            pass
        except Exception as e:
            log_error(e, "do_GET")
            self._send_error_json(OpenDropError())

    def do_POST(self):
        ip = self._get_client_ip()
        lang = getattr(self.server, "language", "en")
        self._body_drained = False

        try:
            self._check_origin()
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            # /api/upload and /api/remote/upload enforce their own stricter
            # limiters (before the token check); every other POST route
            # keeps the generic per-IP budget.
            if path not in ("/api/upload", "/api/remote/upload"):
                if not limiter_general.allow(ip):
                    raise RateLimitError()

            if path == "/api/upload":
                self._route_upload(query, ip)
            elif path == "/api/remote/upload":
                self._route_remote_upload(query, ip)
            elif path == "/api/remote/unlock":
                self._drain_left_body()
                self._route_remote_unlock(query, ip)
            elif path == "/api/remote/disconnect":
                self._drain_left_body()
                self._route_remote_disconnect(query, ip)
            elif path == "/api/remote/screenshot":
                self._drain_left_body()
                self._route_remote_screenshot(query, ip)
            elif path == "/api/remote/rotate":
                self._drain_left_body()
                self._route_remote_rotate(query, ip)
            elif path == "/api/session/unlock":
                # Absorb the (empty) body first: `finish()` would do it,
                # but answering with bytes still queued is what resets the
                # connection on some systems.
                self._drain_left_body()
                self._route_session_unlock(query, ip)
            elif path == "/api/device/pair":
                # Same body-drain as unlock above.
                self._drain_left_body()
                self._route_device_pair(query, ip)
            elif path == "/api/device/prefs":
                # Same body-drain as unlock above.
                self._drain_left_body()
                self._route_device_prefs(query, ip)
            elif path == "/api/device/reset":
                # Same body-drain as unlock above.
                self._drain_left_body()
                self._route_device_reset(query, ip)
            elif path == "/api/device/dissociate":
                # Same body-drain as unlock above.
                self._drain_left_body()
                self._route_device_dissociate(query, ip)
            elif path == "/api/device/pairing":
                # Same body-drain as unlock above.
                self._drain_left_body()
                self._route_device_pairing(query, ip)
            elif path == "/api/settings":
                # Same body-drain as unlock above.
                self._drain_left_body()
                self._route_settings(query, ip)
            else:
                self._drain_left_body()
                self._send_json({"error": t("Unknown route", lang), "code": 404}, 404)
        except OpenDropError as e:
            # An error answer written while the request body is still
            # queued makes the kernel reset the connection: the client then
            # loses the status line and only sees a cut connection.
            self._drain_left_body()
            self._send_error_json(e)
        except ConnectionResetError:
            pass
        except BrokenPipeError:
            pass
        except ssl.SSLError:
            pass
        except Exception as e:
            log_error(e, "do_POST")
            self._drain_left_body()
            try:
                self._send_error_json(OpenDropError())
            except Exception:
                pass

    def _drain_left_body(self) -> None:
        """Swallow a request body that was never read, before answering.

        Bounded in size and time (`_drain_body`), and done at most once per
        request: once `parse_multipart_upload` has started, the remaining
        bytes are no longer where this would look for them.
        """
        if getattr(self, "_body_drained", False):
            return
        self._body_drained = True
        headers = getattr(self, "headers", None)
        if headers is None:
            return
        try:
            length = int(headers.get("Content-Length", 0) or 0)
        except (TypeError, ValueError):
            return
        if length <= 0:
            return
        try:
            self._drain_body(length)
        except Exception:
            # Never let a defensive read break the response path.
            pass

    def _route_qr(self, query: dict, ip: str) -> None:
        # Outside /api/: without this line the route would generate PNGs
        # unbounded, and it hands out the token embedded in the image.
        # MAIN token only: a paired device or a code-unlocked guest session
        # must never be able to fetch a QR that encodes the desktop token.
        if not limiter_general.allow(ip):
            raise RateLimitError()
        self._require_main_token(query)
        url = f"{getattr(self.server, 'scheme', SCHEME)}://{self.server.local_ip}:{self.server.port}/?token={self._token}"
        img = generate_qr_png(url)
        if img is None:
            self._send_json(
                {"error": t("QR code unavailable",
                            getattr(self.server, "language", "en"))}, 500)
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(img)))
        self._send_security_headers()
        self.end_headers()
        self.wfile.write(img)

    def _route_progress(self, query: dict, ip: str) -> None:
        self._check_token(query, ip)
        with transfer_lock:
            state = dict(transfer_state)
        if state["active"] and state["started_at"] and state["received"] > 0:
            elapsed = time.monotonic() - state["started_at"]
            if elapsed > 0:
                speed = state["received"] / elapsed
                state["speed"] = round(speed)
                if speed > 0 and state["size"] > 0:
                    remaining = state["size"] - state["received"]
                    state["eta"] = round(remaining / speed)
                else:
                    state["eta"] = None
        self._send_json(state)

    def _route_info(self, query: dict, ip: str) -> None:
        # Discovery route: the desktop (status poll) and the probe that
        # identifies an OpenDrop server call it before any authentication.
        # So it must not leak anything sensitive: session state is only
        # returned to a valid token bearer or a registered device IP.
        data = {
            "ip": self.server.local_ip,
            "port": self.server.port,
            "lang": getattr(self.server, "language", "en"),
            # Desktop theme choice: the phone page follows it unless
            # the device overrides it locally.
            "theme": getattr(self.server, "theme", DEFAULT_THEME),
        }
        if "token" in query:
            self._check_token(query, ip)
            if self._sessions:
                data["session"] = self._sessions.get_info()
        self._send_json(data)

    def _route_quota(self, query: dict, ip: str) -> None:
        method = self._check_token(query, ip)
        # Pairing extras on both branches: the window flag always, the
        # device token only for the desktop (main token) or a device that
        # already proved it holds that exact token. A guest session token
        # arriving from the same IP must not receive the long-lived secret.
        extras = {
            "pairing": self._pairing_open(),
        }
        if (method in ("main", "device") and self._devices
                and self._devices.is_registered(ip)):
            extras["device"] = self._devices.token
        quota = getattr(self.server, "quota", None)
        if quota is None:
            self._send_json({"usage_bytes": 0, "limit_bytes": 0, **extras})
            return
        self._send_json({
            "usage_bytes": quota.usage(),
            "limit_bytes": quota.limit_bytes,
            **extras,
        })

    def _route_device_status(self, query: dict, ip: str) -> None:
        method = self._check_token(query, ip)
        data = {"my_ip": ip, "associated": bool(self._devices and
                                                self._devices.is_registered(ip))}
        if data["associated"] and method in ("main", "device"):
            # Only the desktop or the paired device itself gets the pairing
            # token and its share_info flag: a mere session-token guest
            # must not harvest the long-lived secret.
            rec = self._devices.get(ip) or {}
            data["device_token"] = self._devices.token
            data["share_info"] = bool(rec.get("share_info"))
        self._send_json(data)

    def _pairing_open(self) -> bool:
        # Monotonic deadline: a clock adjustment cannot extend the window.
        return time.monotonic() < getattr(self.server, "pairing_until", 0.0)

    def _route_device_pair(self, query: dict, ip: str) -> None:
        # Pairing is brute-forced like a session code: limiter_session
        # raises RateLimitError (429) on denial, never caught here.
        if not limiter_session.allow(ip):
            raise RateLimitError()
        device = query.get("device", [""])[0]
        if not self._devices or not validate_token(device, self._devices.token):
            print(f"[OpenDrop] Rejected device pairing ({ip})", flush=True)
            raise TokenInvalidError("Invalid device token")
        # Pairing is only allowed while the desktop explicitly holds a
        # pairing window open (POST /api/device/pairing, main token only).
        # The long-lived device token alone is not consent to register a
        # device, and in particular cannot clear a Disconnect tombstone.
        # The window is single-use: a successful pair consumes it (the
        # desktop's next poll reopens it if it is still showing the QR).
        # A refused registration (full registry) leaves the window open so
        # the user can free a slot and retry, and never clears a tombstone.
        lock = getattr(self.server, "pairing_lock", None)
        if lock is None:
            lock = threading.Lock()
            self.server.pairing_lock = lock
        share_info = query.get("share_info", ["0"])[0] == "1"
        did = query.get("did", [""])[0]
        with lock:
            if not self._pairing_open():
                print(f"[OpenDrop] Rejected device pairing: no pairing window ({ip})",
                      flush=True)
                raise TokenInvalidError("Pairing window closed")
            # ua/did passed explicitly: register() with the defaults would
            # wipe them on an existing record. The tombstone is cleared only
            # after registration actually succeeded (capacity included).
            accepted = self._devices.register(
                ip, ua=self.headers.get("User-Agent", ""), did=did,
                share_info=share_info)
            if not accepted:
                raise DeviceLimitError()
            self.server.pairing_until = 0.0
            # Inside an explicit pairing window the user is pairing this
            # device again on purpose: clear any tombstone this ip/identity
            # left behind at a previous Disconnect.
            self._devices.unrevoke(ip, did)
        print(f"[OpenDrop] Device paired: {ip}", flush=True)
        # A fresh session token, not the QR/main one: the paired page is
        # limited to the routes a device needs.
        self._send_json({"success": True, "token": self._sessions.create(ip=ip),
                         "device": self._devices.token})

    def _route_device_prefs(self, query: dict, ip: str) -> None:
        method = self._check_token(query, ip)
        if method not in ("main", "device"):
            raise TokenInvalidError("Paired device required")
        share_info = query.get("share_info", ["0"])[0] == "1"
        if not self._devices or not self._devices.set_share_info(ip, share_info):
            # After _check_token the IP is registered (or healed) in
            # every pairing flow; a false here means no device record at
            # all (session token without pairing) - nothing to record.
            raise OpenDropError()
        self._send_json({"success": True})

    def _route_devices(self, query: dict, ip: str) -> None:
        # Desktop device list: main token only, no registered-IP or
        # session-token shortcut (it hands out the device token).
        self._require_main_token(query)
        self._send_json({
            "device_token": self._devices.token if self._devices else None,
            "pairing": self._pairing_open(),
            "devices": self._devices.list_devices() if self._devices else [],
        })

    def _route_device_reset(self, query: dict, ip: str) -> None:
        # Desktop reset (main token only, no rate limiter: same class as
        # dissociate). The pairing token changes ONLY here: rotate it,
        # drop every device record, and kill those IPs' sessions.
        self._require_main_token(query)
        ips = [rec["ip"] for rec in self._devices.list_devices()]
        new = self._devices.rotate()
        for target in ips:
            self._devices.remove(target)
            if self._sessions:
                # Kills those devices' sessions; the main (ip=None)
                # session survives - the desktop never locks itself out.
                self._sessions.invalidate_ip(target)
        self._send_json({"success": True, "device_token": new})

    def _route_device_dissociate(self, query: dict, ip: str) -> None:
        target = query.get("ip", [""])[0]
        if target:
            # Another device's IP: the main/QR token only.
            self._require_main_token(query)
        else:
            # Self-dissociation: only the paired device itself (proving the
            # device token) or the desktop main token - a code-unlocked
            # guest session at the same IP must not disconnect the paired
            # device.
            target = ip
            if not (validate_token(query.get("token", [""])[0], self._token)
                    or self._check_device_token(query, ip)):
                raise TokenInvalidError("Not a registered device")
            if not self._devices or not self._devices.is_registered(ip):
                raise TokenInvalidError("Not a registered device")
        if self._devices:
            # Tombstone BEFORE removing: with the record gone, its did
            # would be lost, and the browser's stored device token must
            # not heal this identity back in on its next request.
            rec = self._devices.get(target)
            self._devices.revoke(target, rec.get("did", "") if rec else "")
            self._devices.remove(target)
        if self._sessions:
            # Kills that device's sessions; the main (ip=None) session
            # survives - the desktop never locks itself out.
            self._sessions.invalidate_ip(target)
        self._send_json({"success": True})

    def _route_device_pairing(self, query: dict, ip: str) -> None:
        self._require_main_token(query)
        # Monotonic deadline, same clock as _pairing_open(): a wall-clock
        # jump can neither extend nor shorten the 60 s window.
        self.server.pairing_until = time.monotonic() + 60
        self._send_json({"success": True, "expires_in": 60})

    def _route_settings(self, query: dict, ip: str) -> None:
        # Desktop language/theme: the main/QR token or the paired device
        # itself (proving the device token). A bare registered IP or a
        # code-unlocked guest session token is NOT enough (the backup code
        # is handed to anyone who knows it).
        if not validate_token(query.get("token", [""])[0], self._token):
            if not self._check_device_token(query, ip):
                raise TokenInvalidError()
        # Missing params normalize to the defaults, still 200.
        lang = normalize_lang(query.get("lang", [""])[0])
        theme = normalize_theme(query.get("theme", [""])[0])
        self.server.language = lang
        self.server.theme = theme
        quota = getattr(self.server, "quota", None)
        if quota is not None:
            quota.lang = lang
        # Persist in the server's config dir (temp dir in tests), never
        # in the real user config. Only config.json is touched:
        # devices.json belongs to the DeviceRegistry alone.
        cfg = load_config(self.server.config_dir)
        cfg["language"] = lang
        cfg["theme"] = theme
        save_config(cfg, self.server.config_dir)
        self._send_json({"success": True, "lang": lang, "theme": theme})

    def _route_session_unlock(self, query: dict, ip: str) -> None:
        if not limiter_session.allow(ip):
            raise RateLimitError()
        code = query.get("code", [None])[0]
        if not self._sessions or not self._sessions.validate_code(code):
            print(f"[OpenDrop] Invalid session code ({ip})", flush=True)
            raise TokenInvalidError("Invalid session code")
        # The code opens a new session: already-connected devices are left
        # alone, and unlocking stays possible even after the main session
        # has expired. The session records the caller's IP so dissociate
        # can invalidate it later.
        self._send_json({"success": True, "token": self._sessions.create(ip=ip)})

    # ------------------------------------------------------ remote phone
    def _remote_monitors(self) -> list[dict]:
        now = time.monotonic()
        cache = getattr(self.server, "_remote_monitors_cache", None)
        if cache and now - cache[0] < 15:
            return [dict(m) for m in cache[1]]
        monitors = list_monitors()
        self.server._remote_monitors_cache = (now, monitors)
        return [dict(m) for m in monitors]

    def _configured_remote_destinations(self) -> list[str]:
        cfg = load_config(self.server.config_dir)
        raw = cfg.get("remote_destinations")
        out: list[str] = []
        seen: set[str] = set()
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, str):
                    continue
                text = item.strip()
                if not text:
                    continue
                key = os.path.normcase(os.path.abspath(text))
                if key in seen:
                    continue
                seen.add(key)
                out.append(text)
        return out

    def _remote_destination_entries(self) -> list[dict]:
        lang = getattr(self.server, "language", "en")
        entries = []
        for i, text in enumerate(self._configured_remote_destinations()):
            path = Path(text)
            try:
                available = path.is_dir()
            except OSError:
                available = False
            entries.append({
                "id": i,
                "name": path.name or str(path),
                "parent": path.parent.name or "",
                "available": available,
            })
        if not entries:
            # No folder configured on the PC: the receive folder is the
            # single implicit destination (same as the normal upload).
            entries.append({
                "id": -1,
                "name": t("Receive folder", lang),
                "parent": "",
                "available": True,
            })
        return entries

    def _remote_dest_dirs(self, query: dict) -> list[Path]:
        ids: list[int] = []
        for chunk in query.get("dest", []):
            for piece in chunk.split(","):
                piece = piece.strip()
                if not piece:
                    continue
                try:
                    value = int(piece)
                except ValueError:
                    raise RemoteDestinationError() from None
                if value not in ids:
                    ids.append(value)
        configured = self._configured_remote_destinations()
        if not configured:
            if not ids:
                ids = [-1]
            if ids != [-1]:
                raise RemoteDestinationError()
            return [Path(self._download_dir)]
        if not ids:
            raise RemoteDestinationError("Select at least one folder")
        if len(ids) > MAX_DESTINATIONS:
            raise RemoteTooManyDestinationsError()
        dirs: list[Path] = []
        for value in ids:
            if value < 0 or value >= len(configured):
                raise RemoteDestinationError()
            path = Path(configured[value])
            if not path.is_dir():
                raise RemoteDestinationError()
            dirs.append(path)
        return dirs

    def _route_remote_unlock(self, query: dict, ip: str) -> None:
        if not limiter_remote.allow(ip):
            raise RateLimitError()
        code = query.get("code", [""])[0]
        remote = self.server.remote
        if not remote.validate_code(code):
            print(f"[OpenDrop] Invalid remote code ({ip})", flush=True)
            raise RemoteCodeInvalidError()
        token = remote.create_session(ip=ip)
        self._send_json({"success": True, "rtoken": token,
                         "expires_in": remote.session_ttl})

    def _route_remote_disconnect(self, query: dict, ip: str) -> None:
        token = self._require_remote(query)
        self.server.remote.invalidate_session(token)
        self._send_json({"success": True})

    def _route_remote_info(self, query: dict, ip: str) -> None:
        self._require_remote(query)
        remote = self.server.remote
        system = platform.system()
        started = getattr(self.server, "started_at", time.monotonic())
        self._send_json({
            "hostname": socket.gethostname(),
            "platform": system or "Unknown",
            "ip": self.server.local_ip,
            "port": self.server.port,
            "language": getattr(self.server, "language", "en"),
            "theme": getattr(self.server, "theme", DEFAULT_THEME),
            "version": getattr(self.server, "version", ""),
            "uptime_seconds": max(0, int(time.monotonic() - started)),
            "active_sessions": remote.active_sessions(),
            "session_expires_in": remote.session_ttl,
            "monitors": self._remote_monitors(),
            "destinations": self._remote_destination_entries(),
            "max_destinations": MAX_DESTINATIONS,
        })

    def _route_remote_state(self, query: dict, ip: str) -> None:
        self._require_main_token(query)
        remote = self.server.remote
        self._send_json({
            "code": remote.code,
            "rotated_at": remote.rotated_at,
            "active_sessions": remote.active_sessions(),
        })

    def _route_remote_rotate(self, query: dict, ip: str) -> None:
        self._require_main_token(query)
        remote = self.server.remote
        code = remote.rotate()
        self._send_json({"success": True, "code": code,
                         "active_sessions": remote.active_sessions()})

    def _route_remote_screenshot(self, query: dict, ip: str) -> None:
        self._require_remote(query)
        if not limiter_screenshot.allow(ip):
            raise RateLimitError()
        monitor = _int_param(query, "monitor", 0)
        if monitor < 1:
            raise ScreenNotFoundError()
        try:
            png = capture_monitor(monitor)
        except ScreenNotFound:
            raise ScreenNotFoundError() from None
        except ScreenCaptureUnavailable as e:
            log_error(e, "remote screenshot")
            raise ScreenUnavailableError() from None
        # The PNG is built in memory (Windows) or a temp file removed
        # before answering: nothing is left on the PC after the send.
        self._send_bytes(png, "image/png", {
            "Content-Disposition": f'inline; filename="screen-{monitor}.png"',
            "X-OpenDrop-Monitor": str(monitor),
        })

    def _write_stream_frame(self, boundary: str, frame: bytes) -> None:
        head = (f"--{boundary}\r\nContent-Type: image/jpeg\r\n"
                f"Content-Length: {len(frame)}\r\n\r\n").encode("ascii")
        self.wfile.write(head + frame + b"\r\n")
        self.wfile.flush()

    def _route_remote_stream(self, query: dict, ip: str) -> None:
        """MJPEG live view of one monitor for a scoped remote session.

        The response is an endless multipart/x-mixed-replace feed consumed
        natively by an <img> element. Frames are captured and JPEG-encoded
        in memory only (nothing touches disk). The loop stops when the
        phone disconnects, the remote session is invalidated/rotated, or
        the STREAM_MAX_SECONDS hard cap is reached. ``hq=1`` selects the
        sharper recording profile (larger frames, higher JPEG quality)
        while keeping the same slot cap and session checks.
        """
        global _active_streams
        token = self._require_remote(query)
        if not limiter_stream.allow(ip):
            raise RateLimitError()
        monitor = _int_param(query, "monitor", 0)
        if monitor < 1:
            raise ScreenNotFoundError()
        with _stream_lock:
            if _active_streams >= STREAM_MAX_CONCURRENT:
                raise RateLimitError()
            _active_streams += 1
        frames = None
        try:
            remote = self.server.remote
            hq = query.get("hq", ["0"])[0] == "1"
            frames = iter_jpeg_frames(
                monitor, fps=STREAM_FPS,
                max_width=STREAM_HQ_MAX_WIDTH if hq else STREAM_MAX_WIDTH,
                quality=STREAM_HQ_JPEG_QUALITY if hq else STREAM_JPEG_QUALITY,
                should_stop=lambda: not remote.validate_session(token)[0])
            try:
                first = next(frames)
            except StopIteration:
                raise ScreenUnavailableError() from None
            except ScreenNotFound:
                raise ScreenNotFoundError() from None
            except ScreenCaptureUnavailable as e:
                log_error(e, "remote stream")
                raise ScreenUnavailableError() from None
            try:
                self.send_response(200)
                self.send_header("Content-Type",
                                 f"multipart/x-mixed-replace; boundary="
                                 f"{STREAM_BOUNDARY}")
                self.send_header("Pragma", "no-cache")
                self.send_header("Connection", "close")
                self._send_security_headers()
                self.end_headers()
                self.close_connection = True
                old_timeout = None
                try:
                    old_timeout = self.connection.gettimeout()
                    self.connection.settimeout(STREAM_WRITE_TIMEOUT)
                except OSError:
                    old_timeout = None
                started = time.monotonic()
                try:
                    self._write_stream_frame(STREAM_BOUNDARY, first)
                    for frame in frames:
                        if time.monotonic() - started > STREAM_MAX_SECONDS:
                            break
                        self._write_stream_frame(STREAM_BOUNDARY, frame)
                except OSError:
                    pass  # client went away, timed out, or closed the viewer
                except Exception as e:
                    # Headers are already on the wire: end the stream cleanly
                    # instead of letting do_GET try to send a JSON error.
                    log_error(e, "remote stream")
                finally:
                    if old_timeout is not None:
                        try:
                            self.connection.settimeout(old_timeout)
                        except OSError:
                            pass
            except OSError:
                pass  # client vanished before/while headers were written
        finally:
            close = getattr(frames, "close", None)
            if callable(close):
                try:
                    close()
                except Exception:
                    pass
            with _stream_lock:
                _active_streams -= 1

    def _route_remote_upload(self, query: dict, ip: str) -> None:
        upload_id = query.get("upload", [""])[0]
        cancel = query.get("cancel", [""])[0] == "1"
        try:
            offset_hint = int(query.get("offset", ["0"])[0] or 0)
        except ValueError:
            offset_hint = 0
        if offset_hint < 0:
            offset_hint = 0
        if upload_id and (offset_hint > 0 or cancel):
            if not limiter_part.allow(ip):
                raise RateLimitError()
        else:
            if not limiter_upload.allow(ip):
                raise RateLimitError("Too many uploads, try again in a moment")
        if upload_id and not re.fullmatch(r"[0-9a-f]{8,32}", upload_id):
            raise MultipartParseError("Invalid upload id")
        offset = _int_param(query, "offset", 0)

        owner = self._require_remote(query)
        if not upload_id:
            raise MultipartParseError("Invalid upload id")
        store = self.server.remote_uploads
        if cancel:
            try:
                store.cancel(upload_id, owner)
            except UploadAccessError:
                raise TokenInvalidError("Not your upload") from None
            self._send_json({"success": True})
            return

        try:
            cached = store.completed_result(upload_id, owner)
        except UploadAccessError:
            raise TokenInvalidError("Not your upload") from None
        if cached is not None:
            self._send_json(cached)
            return

        name = query.get("name", [""])[0]
        safe_name = sanitize_filename(name)
        if not safe_name or not is_safe_path(self._download_dir, safe_name):
            raise FilenameUnsafeError("File name not allowed")
        total = _int_param(query, "total", 0)
        last = query.get("last", ["0"])[0] == "1"
        # Destination ids are validated before the body is read.
        dest_dirs = self._remote_dest_dirs(query)

        content_type = self.headers.get("Content-Type", "")
        content_length = _content_length(self.headers)
        if "multipart/form-data" not in content_type:
            raise MultipartParseError("Invalid request format")

        # Global quota: a remote send lands in real folders too, so it is
        # bounded by the same ceiling as a normal upload. The full cost
        # (total * destination copies) is reserved at offset 0 and held
        # across slices; a later slice selecting more folders grows the
        # hold before its body is read.
        quota = getattr(self.server, "quota", None)
        copies = max(1, len(dest_dirs))

        # All work for one upload id is serialized: concurrent retries of
        # the final slice see the first one's cached result instead of
        # racing to copy the file several times.
        with store.lock(upload_id):
            try:
                cached = store.completed_result(upload_id, owner)
            except UploadAccessError:
                raise TokenInvalidError("Not your upload") from None
            if cached is not None:
                self._send_json(cached)
                return

            staging_path = store.staging_path(upload_id)
            if offset == 0:
                store.prune()
                try:
                    rec = store.begin(upload_id, owner, total, copies)
                except UploadAccessError:
                    raise TokenInvalidError("Not your upload") from None
                rec_total = rec.total
                rec_reserved = rec.reserved
            else:
                try:
                    rec = store.ensure_slice(upload_id, owner, copies)
                except UploadAccessError:
                    raise TokenInvalidError("Not your upload") from None
                if rec is None:
                    self._send_json({"success": False, "size": 0}, status=409)
                    return
                if not staging_path.exists():
                    try:
                        store.drop(upload_id, owner)
                    except UploadAccessError:
                        pass
                    self._send_json({"success": False, "size": 0}, status=409)
                    return
                rec_total = rec.total
                rec_reserved = rec.reserved

            # Per-slice body reservation: only the part of the announced
            # body not already covered by this upload's full hold.
            slice_extra = 0
            if quota is not None and quota.enabled:
                slice_extra = max(0, content_length - rec_reserved)
                try:
                    quota.reserve(slice_extra)
                except BaseException:
                    try:
                        store.drop(upload_id, owner)
                    except UploadAccessError:
                        pass
                    raise
            try:
                self._body_drained = True
                old_timeout = self.connection.gettimeout()
                self.connection.settimeout(UPLOAD_IDLE_TIMEOUT)
                try:
                    _name, error, _digest, committed = parse_multipart_upload(
                        self.rfile, content_type, content_length, str(store.root),
                        staging=(staging_path, offset, rec_total),
                    )
                except TimeoutError as e:
                    log_error(e, "remote upload")
                    raise MultipartParseError(
                        "Transfer interrupted (the connection stalled)") from None
                except DiskError:
                    raise
                except Exception as e:
                    log_error(e, "remote upload parse")
                    raise MultipartParseError("Cannot read the uploaded file") from e
                finally:
                    try:
                        self.connection.settimeout(old_timeout)
                    except OSError:
                        pass
            except DiskError:
                # A write failure must not leave an unreserved staging file
                # or a held quota reservation behind.
                try:
                    store.drop(upload_id, owner)
                except UploadAccessError:
                    pass
                raise
            finally:
                if quota is not None and quota.enabled and slice_extra:
                    quota.release(slice_extra)

            if error:
                if error == "offset mismatch":
                    self._send_json({"success": False, "size": committed}, status=409)
                    return
                # Any other parse failure aborts this send: release the
                # quota hold and remove the staging file so a malformed
                # slice (or one trying to overshoot the announced total)
                # cannot park staging for hours.
                try:
                    store.drop(upload_id, owner)
                except UploadAccessError:
                    pass
                if error == "file exceeds total":
                    self._send_json({"success": False, "size": committed},
                                    status=409)
                    return
                if "unsafe" in error:
                    raise FilenameUnsafeError(error)
                raise MultipartParseError(error)

            # A slice may never push staging past the announced total size:
            # otherwise a phone client could lie about `total` to bypass the
            # quota hold and park an oversized staging file for hours.
            if committed > rec_total:
                try:
                    store.drop(upload_id, owner)
                except UploadAccessError:
                    pass
                self._send_json({"success": False, "size": 0}, status=409)
                return

            if not last:
                self._send_json({"success": True, "size": committed})
                return
            if committed != rec_total:
                # A final slice that does not complete the announced size
                # ends this send: do not keep its staging file or hold
                # the quota reservation for up to 12 h.
                try:
                    store.drop(upload_id, owner)
                except UploadAccessError:
                    pass
                self._send_json({"success": False, "size": committed}, status=409)
                return
            try:
                file_hash = sha256_file(staging_path)
            except OSError as e:
                log_error(e, "remote upload hash")
                try:
                    store.drop(upload_id, owner)
                except UploadAccessError:
                    pass
                raise DiskError("Cannot read the uploaded file") from e
            try:
                result = store.finish(upload_id, owner, safe_name, dest_dirs,
                                      rec_total, file_hash)
            except UploadAccessError:
                raise TokenInvalidError("Not your upload") from None
            except DiskError:
                raise
            except OSError as e:
                log_error(e, "remote upload finalize")
                raise DiskError("Cannot finalize the uploaded file") from e
            self._send_json(result)

    def _route_files(self, query: dict, ip: str) -> None:
        self._check_token(query, ip)
        if not limiter_download.allow(ip):
            raise RateLimitError()
        self._handle_list_files()

    def _route_download(self, query: dict, path: str, ip: str) -> None:
        self._check_token(query, ip)
        if not limiter_download.allow(ip):
            raise RateLimitError()
        filename = unquote(path[len("/api/download/"):])
        self._handle_download_file(filename)

    def _route_upload(self, query: dict, ip: str) -> None:
        upload_id = query.get("upload", [""])[0]
        cancel = query.get("cancel", [""])[0] == "1"
        # Lenient offset read, only to pick the right limiter bucket; the
        # strict parse (a 400 on malformed or negative) runs AFTER the
        # limiters below, so junk params cannot bypass the per-IP budgets
        # that do_POST no longer applies to this route. Malformed values
        # are classified as a fresh upload (the expensive bucket).
        try:
            offset_hint = int(query.get("offset", ["0"])[0] or 0)
        except ValueError:
            offset_hint = 0
        if offset_hint < 0:
            offset_hint = 0

        # Limiters replace the generic per-IP budget for this path, and
        # they run BEFORE validation and _check_token so junk requests and
        # token guessing both stay bounded. A new upload (offset 0, or a
        # legacy whole-file request) is the expensive one and keeps
        # limiter_upload; a continuation or a cancel is cheap and goes
        # through limiter_part, which still bounds guessing at a sane rate.
        if upload_id and (offset_hint > 0 or cancel):
            if not limiter_part.allow(ip):
                raise RateLimitError()
        else:
            if not limiter_upload.allow(ip):
                raise RateLimitError("Too many uploads, try again in a moment")

        # The id is a routing key, not a secret: reject malformed values
        # (cheap regex, no I/O) now that the budget is charged.
        if upload_id and not re.fullmatch(r"[0-9a-f]{8,32}", upload_id):
            raise MultipartParseError("Invalid upload id")
        offset = _int_param(query, "offset", 0)

        self._check_token(query, ip)

        if cancel:
            self._handle_upload_cancel(upload_id, query)
            return
        if not upload_id:
            # Legacy whole-file request (no staging params): byte-for-byte
            # the old path, so a cached page keeps working.
            self._handle_upload()
            return

        name = query.get("name", [""])[0]
        safe_name = sanitize_filename(name)
        if not safe_name or not is_safe_path(self._download_dir, safe_name):
            raise FilenameUnsafeError("File name not allowed")
        total = _int_param(query, "total", 0)
        last = query.get("last", ["0"])[0] == "1"
        self._handle_upload(upload_id=upload_id, safe_name=safe_name,
                            offset=offset, total=total, last=last)

    def _handle_upload_cancel(self, upload_id: str, query: dict) -> None:
        """Unlink this send's staging file (a body-less best-effort cleanup).

        Only a `.part` staging file is ever removed, and only one whose
        name was already validated, so a cancel can never touch a real
        received file.
        """
        name = query.get("name", [""])[0]
        safe_name = sanitize_filename(name)
        if not upload_id or not safe_name or not is_safe_path(self._download_dir, safe_name):
            raise FilenameUnsafeError("File name not allowed")
        staging = Path(self._download_dir) / f"{safe_name}.{upload_id}.part"
        # The aborted slice's thread - or a Windows AV scanner - can still
        # hold the file for a few milliseconds, and on Windows an open
        # handle denies the unlink. A few short retries turn that race
        # into a clean cancel instead of an orphaned .part (the client's
        # cleanup is fire-and-forget and will not try again).
        last_err = None
        for _ in range(3):
            try:
                staging.unlink()
                last_err = None
                break
            except FileNotFoundError:
                last_err = None    # already gone: the goal is met
                break
            except OSError as e:
                last_err = e
                time.sleep(0.1)
        if last_err is not None:
            log_error(last_err, "upload cancel")
            raise DiskError("Cannot remove the partial upload")
        with transfer_lock:
            # Only clear a transfer that is actually this send's: never
            # lie about someone else's in-flight upload.
            if transfer_state.get("upload_id") == upload_id:
                transfer_state.update({"active": False, "done": False, "error": None})
        self._send_json({"success": True})

    def _drain_body(self, content_length: int) -> None:
        """Absorb (without writing to disk) part of a rejected body.

        When we reject before reading, the client is often still writing:
        without this read the connection drops mid-upload and the browser
        loses the error message (it shows a connection cut instead of the
        507). Bounded in size and time so a slow client cannot stall us.
        """
        remaining = max(0, min(content_length, MAX_DRAIN_BYTES))
        if remaining == 0:
            return
        deadline = time.monotonic() + MAX_DRAIN_SECONDS
        old_timeout = None
        try:
            old_timeout = self.connection.gettimeout()
            self.connection.settimeout(0.5)
            while remaining > 0 and time.monotonic() < deadline:
                try:
                    chunk = self.rfile.read(min(remaining, CHUNK_SIZE))
                except OSError:
                    break
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            pass
        finally:
            try:
                self.connection.settimeout(old_timeout)
            except OSError:
                pass

    def _handle_upload(self, upload_id=None, safe_name=None, offset=0, total=0,
                       last=False):
        content_type = self.headers.get("Content-Type", "")
        content_length = _content_length(self.headers)

        if "multipart/form-data" not in content_type:
            raise MultipartParseError("Invalid request format")

        staging = None
        staging_path = None
        if upload_id is not None:
            # Chunked slice: the destination is the staging file, named
            # from the already-validated query name + this send's id.
            dest_dir = Path(self._download_dir)
            staging_path = dest_dir / f"{safe_name}.{upload_id}.part"
            # The staging name is computed, not taken from the user: make
            # sure a pre-existing symlink/junction under that name cannot
            # redirect the write outside the receive folder.
            if not is_safe_path(self._download_dir, staging_path.name):
                raise FilenameUnsafeError("File name not allowed")
            staging = (staging_path, offset)
            # This send already completed and its final response was lost:
            # answer the retried slice with the recorded result instead of
            # rebuilding the file. A single-slice send (the common case)
            # retries at offset 0, where the resync branch below never
            # runs, so the check has to happen here - otherwise the file
            # completes a second time and a duplicate lands next to it.
            rec = _completed_lookup(upload_id)
            if rec is not None:
                fname, fsize, fdigest, _ts = rec
                with transfer_lock:
                    transfer_state.update({
                        "active": False, "filename": fname,
                        "size": fsize, "received": fsize,
                        "done": True, "error": None,
                        "upload_id": None,
                    })
                self._send_json({"success": True, "filename": fname,
                                 "size": fsize, "sha256": fdigest})
                return
            # Fast resyncs, answered before the body is read: a slice that
            # points past the staging file (or at one that is gone) is
            # healed by the client restarting from the size we report.
            if offset > 0:
                try:
                    actual = staging_path.stat().st_size
                except OSError:
                    actual = 0
                if actual < offset:
                    # The slice was refused before it started: keep the
                    # desktop progress honest by reporting the size the
                    # client is about to resync to, not the offset it
                    # asked for.
                    with transfer_lock:
                        transfer_state.update({
                            "active": True, "received": actual,
                            "size": total, "done": False, "error": None,
                            "upload_id": upload_id,
                        })
                    self._send_json({"success": False, "size": actual}, status=409)
                    return

        # Global quota: scan the folder + reserve the announced space
        # (raises 507 if the upload would exceed the quota).
        quota = getattr(self.server, "quota", None)
        if quota is not None:
            quota.reserve(content_length)

        # A slice reports the whole file's size (from the query) so the
        # progress math is stable across slices; a legacy request reports
        # the body length as before.
        state_size = total if upload_id is not None else content_length
        with transfer_lock:
            transfer_state.update({
                "active": True, "filename": "", "size": state_size,
                "received": offset, "done": False, "error": None,
                "upload_id": upload_id,
            })
            # Keep the clock from a first slice so speed/ETA stay coherent
            # across the whole send rather than restarting every slice.
            if offset == 0 or upload_id is None:
                transfer_state["started_at"] = time.monotonic()

        def on_progress(received):
            with transfer_lock:
                # Across slices, progress is committed-plus-current bytes.
                transfer_state["received"] = offset + received

        # From here the body is being consumed: any later error must not
        # try to re-read it (see `_drain_left_body`).
        self._body_drained = True
        # While the body is being read, the longer upload idle window
        # applies; the connection's usual timeout is restored in the
        # finally below, so keep-alive and small requests are unchanged.
        old_timeout = self.connection.gettimeout()
        self.connection.settimeout(UPLOAD_IDLE_TIMEOUT)
        try:
            parsed_name, error, file_hash, committed = parse_multipart_upload(
                self.rfile, content_type, content_length,
                self._download_dir, on_progress=on_progress, staging=staging,
            )
            if upload_id is None:
                # Legacy mode: the parser uniquified the name on create, so
                # its answer is the real final name. In staging mode the
                # parser's name is just the .part file's — the query name
                # (already validated above) stays authoritative for the
                # completion rename.
                safe_name = parsed_name
        except TimeoutError as e:
            # The client stopped sending for longer than the idle window.
            # Honest message: nothing was read, and no path is leaked.
            with transfer_lock:
                transfer_state.update({"active": False, "error": "Transfer interrupted"})
            log_error(e, "upload parse")
            raise MultipartParseError(
                "Transfer interrupted (the connection stalled)")
        except DiskError as e:
            with transfer_lock:
                transfer_state.update({"active": False, "error": e.message})
            raise
        except Exception as e:
            with transfer_lock:
                transfer_state.update({"active": False, "error": "File read error"})
            log_error(e, "upload parse")
            raise MultipartParseError("Cannot read the uploaded file")
        finally:
            try:
                self.connection.settimeout(old_timeout)
            except OSError:
                pass
            # The reservation only covers the write itself: a failed
            # upload does not block the next ones.
            if quota is not None:
                quota.release(content_length)

        if error:
            if error == "offset mismatch":
                # Race fallback: the staging file shrank between our pre-check
                # and the append. Answer a resync; the client adopts this
                # size and continues from there.
                self._send_json({"success": False, "size": committed}, status=409)
                return
            with transfer_lock:
                transfer_state.update({"active": False, "error": error})
            if "unsafe" in error:
                raise FilenameUnsafeError(error)
            raise MultipartParseError(error)

        dest_dir = Path(self._download_dir)

        if upload_id is not None and not last:
            # A middle slice: stay active so the desktop progress keeps
            # moving, and answer the committed byte count (the client's
            # single source of truth for the next offset).
            with transfer_lock:
                transfer_state.update({
                    "active": True, "received": committed, "size": total,
                    "done": False, "error": None,
                })
            self._send_json({"success": True, "size": committed})
            return

        if upload_id is not None and last:
            # Final slice: verify the staging file is exactly the promised
            # size, hash the whole thing, then move it onto a freshly
            # claimed (uniquified) final name.
            if committed != total:
                self._send_json({"success": False, "size": committed}, status=409)
                return
            try:
                file_hash = sha256_file(staging_path)
            except OSError as e:
                log_error(e, "upload hash")
                raise DiskError("Cannot read the uploaded file")
            claim, final_name = open_dest_exclusive(dest_dir, safe_name)
            try:
                claim.close()
            except OSError:
                pass
            try:
                os.replace(staging_path, dest_dir / final_name)
            except OSError as e:
                # The claimed name is still an empty file we own: take it
                # back, or a failed finalize parks junk next to the
                # staging file forever.
                try:
                    (dest_dir / final_name).unlink()
                except OSError:
                    pass
                log_error(e, "upload rename")
                raise DiskError("Cannot finalize the uploaded file")
            dest = dest_dir / final_name
            file_size = committed
            with transfer_lock:
                transfer_state.update({
                    "active": False, "filename": final_name, "size": file_size,
                    "received": file_size, "done": True, "error": None,
                    "upload_id": None,
                })
            # Remember the result before answering: if this 200 is lost,
            # the retried last slice must land on the same outcome (see
            # completed_uploads).
            _completed_record(upload_id, final_name, file_size, file_hash)
            _log_received(final_name, file_size, dest)
            self._send_json({"success": True, "filename": final_name,
                             "size": file_size, "sha256": file_hash})
            return

        # Legacy whole-file upload (unchanged behavior).
        dest = dest_dir / safe_name
        try:
            file_size = dest.stat().st_size
        except OSError:
            file_size = 0

        with transfer_lock:
            transfer_state.update({
                "active": False, "filename": safe_name, "size": file_size,
                "received": file_size, "done": True, "error": None,
            })

        _log_received(safe_name, file_size, dest)
        # Never the server's real path: the client only needs the name,
        # size and hash (see SECURITY.md, "Routes and paths").
        resp = {"success": True, "filename": safe_name, "size": file_size}
        if file_hash:
            resp["sha256"] = file_hash
        self._send_json(resp)

    def _handle_list_files(self):
        share_dir = Path(self._share_dir)
        if not share_dir.exists():
            self._send_json({"files": []})
            return
        files = []
        try:
            for f in sorted(share_dir.iterdir()):
                # A symlink/junction inside the shared folder that points
                # outside it is never advertised (downloads refuse it too).
                if f.is_file() and is_safe_path(str(share_dir), f.name):
                    files.append({"name": f.name, "size": f.stat().st_size})
        except OSError as e:
            log_error(e, "list_files")
            raise OpenDropError("Cannot read the share folder")
        self._send_json({"files": files})

    def _handle_download_file(self, filename: str):
        share_dir = Path(self._share_dir)
        if not is_safe_path(str(share_dir), filename):
            raise FilenameUnsafeError("Path not allowed")
        filepath = share_dir / filename
        if not filepath.exists():
            raise FileDeletedError("File not found")
        if not filepath.is_file():
            raise DownloadError("The path does not match a file")

        try:
            file_size = filepath.stat().st_size
        except OSError as e:
            log_error(e, "download stat")
            raise OpenDropError("Cannot access the file")

        # HTTP Range (RFC 9110): an interrupted download resumes with
        # bytes=N- instead of starting over. A usable single range is a
        # 206, an impossible one a 416 with an empty body, and
        # everything else stays the plain 200 (a server MAY ignore a
        # Range it does not want).
        rng = _parse_range(self.headers.get("Range"), file_size)

        if rng == "unsatisfiable":
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.send_header("Content-Length", "0")
            self._send_security_headers()
            self.end_headers()
            return

        if isinstance(rng, tuple):
            start, end = rng
            length = end - start + 1
            self.send_response(206)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", _content_disposition(filename))
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self._send_security_headers()
            self.end_headers()
            try:
                with open(filepath, "rb") as f:
                    f.seek(start)
                    # Exactly the promised bytes, never one more: a
                    # drift from Content-Length would break keep-alive
                    # for the next request on the connection.
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(CHUNK_SIZE, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
            except (ConnectionResetError, BrokenPipeError):
                pass
            except OSError as e:
                log_error(e, "download stream")
                raise OpenDropError("File read error")
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", _content_disposition(filename))
        self.send_header("Content-Length", str(file_size))
        self.send_header("Accept-Ranges", "bytes")
        self._send_security_headers()
        self.end_headers()

        try:
            with open(filepath, "rb") as f:
                while True:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (ConnectionResetError, BrokenPipeError):
            pass
        except OSError as e:
            log_error(e, "download stream")
            raise OpenDropError("File read error")


def create_server(ip: str, port: int, token: str, download_dir: str, share_dir: str,
                  session_expires_in: int = 3600, trust_proxy: bool = False,
                  session_code: str | None = None,
                  tls_cert_dir: str | Path | None = None,
                  global_quota_bytes: int = 0,
                  language: str = "en",
                  theme: str = DEFAULT_THEME,
                  devices: DeviceRegistry | None = None,
                  config_dir: str | Path | None = None,
                  remote: RemoteAccess | None = None,
                  version: str = "") -> ThreadedHTTPServer:
    language = normalize_lang(language)
    theme = normalize_theme(theme)
    # Pairing state: the device registry lives in the config dir (the
    # real one in production, a temp dir in tests), so pairing survives
    # restarts. pairing_until is the pairing window deadline (0 = closed);
    # the web tasks open it.
    if config_dir is None:
        config_dir = get_config_dir()
    if devices is None:
        devices = DeviceRegistry(config_dir)
    # Remote phone access: its code lives in remote.json under the config
    # dir (generated on first start, rotated only from the desktop).
    if remote is None:
        remote = RemoteAccess(config_dir)
    sessions = SessionManager(expires_in=session_expires_in, code=session_code)
    sessions.register(token)
    sessions.start_cleanup()
    original_init = OpenDropHandler.__init__

    def patched_init(self, *args, **kwargs):
        original_init(self, *args, token=token, download_dir=download_dir,
                      share_dir=share_dir, sessions=sessions,
                      devices=devices, **kwargs)

    handler = type("Handler", (OpenDropHandler,), {"__init__": patched_init})

    # On Windows, SO_REUSEADDR allows a double bind: two OpenDrop servers
    # could coexist on the same port with different tokens and codes (the
    # phone would then land on the wrong one). Refuse.
    listener = _probe_listener(port)
    if listener == "opendrop":
        raise PortInUseError(t(
            "Another OpenDrop server is already running on port {port}.",
            language, port=port))
    if listener == "other":
        raise PortInUseError(t(
            "Port {port} is already in use by another program.",
            language, port=port))

    server = ThreadedHTTPServer(("0.0.0.0", port), handler)
    server.local_ip = ip
    server.port = port
    server.sessions = sessions
    # Device pairing (task 2): registry + config dir + window deadline.
    server.devices = devices
    server.config_dir = config_dir
    server.remote = remote
    server.version = version
    server.started_at = time.monotonic()
    server.pairing_until = 0.0
    server.pairing_lock = threading.Lock()
    server.trust_proxy = trust_proxy
    server.scheme = SCHEME
    server.language = language
    # Desktop light/dark choice, mirrored to the phone page.
    server.theme = theme
    # Global receive-folder quota (0 = unlimited). The folder is scanned on
    # every upload; the reservation is thread-safe.
    server.quota = QuotaTracker(download_dir, global_quota_bytes, lang=language)
    server.remote_uploads = RemoteUploadStore(quota=server.quota)

    # TLS: a leaf signed by the persistent local CA (re-signed when the
    # IP changes; the CA itself never changes, so a device that trusts
    # it once keeps a green padlock - see GET /ca.crt).
    # Clients probing the port in plain text fail the handshake, which
    # handle_error swallows silently.
    #
    # The listening socket stays plain TCP on purpose: the context is handed
    # to each handler, which wraps its own connection in setup() (worker
    # thread). See the comment there for why.
    cert_path, key_path = ensure_certificate(ip, directory=tls_cert_dir)
    ca_path, _ca_key_path = ensure_ca(directory=tls_cert_dir)
    # Served by the /ca.crt branch above (the key never leaves disk).
    server.ca_path = ca_path
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(str(cert_path), str(key_path))
    server.ssl_context = context
    return server
