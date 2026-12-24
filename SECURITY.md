# OpenDrop - Threat Model

## Goal

OpenDrop is a file transfer tool for local networks (LAN).
It's meant for personal use, on a home or office network.

Install and getting started: see [README.md](README.md).

---

## What OpenDrop protects

### 1. Unauthorized access

- Every session gets a random 32-character token ([a-zA-Z0-9],
  62^32 combinations)
- Tokens expire after a configurable period
  (`session_expires_in` in config.json, default: 1 hour)
- Expired tokens are cleaned up automatically
- A periodic sweep of expired sessions runs in the background
- The request origin (`Origin`) is checked against the server's real URL
  (HTTPS + IP + port): any foreign origin, and especially an HTTP origin,
  gets 403
- Without a QR code, the session code (6 characters, unambiguous alphabet:
  31 letters/digits with no O/0/I/1/L, so 31^6 = 887 503 681 combinations)
  unlocks the device: it's capped at 5 tries / minute / IP, the comparison
  runs in constant time (`secrets.compare_digest`), and it ignores case and
  separators
- The code doesn't expire on its own: it lives as long as `session.json`
  and only changes on rotation (desktop Reset button, `--rotate-token`,
  "New token on start" checkbox). On rotation, the previous code goes invalid
  right away (tested)
- The code still works once the token has expired: that's the backup
  function (tested)
- Unlocking hands out a fresh 32-character token with the same rights: each
  unlocked device gets its own token, no rights are granular
- **A registered IP is not a credential**: DHCP leases move between
  devices, so the bare source address is never trusted. A paired browser
  proves its long-lived pairing token (`device=`, compared in constant
  time) plus its device id (`did=`), which heals a moved IP. Settings,
  preferences, self-dissociation and the device-token fields of
  `/api/device/status` and `/api/quota` require the main token or that
  device token; a session token obtained from the backup code cannot read
  the device token or change settings. `/qr` and `/api/devices` require
  the main token only
- **Pairing window is explicit, single-use and monotonic**: `POST
  /api/device/pair` is accepted only while the main-token-only
  `POST /api/device/pairing` window is open. The 60 s deadline uses
  `time.monotonic()` (a wall-clock change can neither extend nor shorten
  it), and a successful pair checks and consumes the window atomically
  under a lock. A refused pairing (e.g. the registry is full) leaves the
  window open without clearing any tombstone. The device registry holds
  at most 64 records: a new device is refused with HTTP 409 `Device limit
  reached` (translated in French) instead of silently evicting an existing
  paired device; a known `did` moving to a new IP still deduplicates its
  old record first and keeps working at capacity
- Every route marked "token required" in the section 5 table is enforced
  server-side; a missing or expired token gives 403
- **Remote access has its own 8-character access code** (`ABCD-EFGH`,
  31^8 = 852 891 037 441 combinations, grouped, constant-time compare,
  case/separator insensitive) stored in `remote.json` beside
  `config.json`/`session.json`, generated automatically on first start and
  rotated only from the desktop (main-token route / Tauri command); phones
  never rotate it and `/api/info` never exposes it. Unlock attempts are
  capped at 5 / minute / IP, and rotation disconnects every phone
- A phone that unlocks the remote code gets a **scoped `rtoken`** (32
  random characters, 8 h default TTL, kept in memory only, one per
  unlock). It is accepted only by `/api/remote/*` via `rtoken=`; regular
  `/api/*` token checks never accept it, remote routes reject regular
  session tokens, and state/rotate need the main token.
  `POST /api/remote/disconnect` invalidates the caller's token and
  rotation clears every remote session

### 2. Dangerous paths

- On upload, the name is reduced to its basename, dangerous characters
  (`< > : " / \ | ? *`, control chars) are swapped for `_`, leading and
  trailing dots and spaces are dropped, and Windows reserved names (CON,
  PRN, COM1...) are rejected even when followed by trailing spaces/dots:
  only the file name is left
- On download, the path is resolved against the share folder (is_safe_path,
  with `realpath`): any attempt to get out of the folder (`..`, the `/`
  separator, a symlink/junction) gives 400 "Path not allowed". The
  containment test compares resolved path COMPONENTS case-insensitively
  (`normcase` + `commonpath`), so a sibling prefix folder, a mixed-case
  Windows path or a different drive/UNC path is refused too
- The share listing (`/api/files`) only advertises entries whose resolved
  path stays inside the share folder; external links are hidden. Chunked
  upload staging names (including the computed `.part` name) are checked
  the same way, so a pre-existing link cannot redirect a write outside
  the receive folder
- Only files inside the share folder are downloadable
- Remote uploads never take paths from the phone: they carry destination
  ids picked from the server-side `remote_destinations` config (at most
  10 per send). Unknown/negative/out-of-range ids, missing or non-folder
  destinations and more than 10 ids are rejected before the body is read;
  when the list is empty only the implicit receive-folder id is accepted.
  The file goes through the same filename sanitization and is staged in a
  per-server temporary folder outside every destination; it is copied
  into each selected folder with its own uniquified name when the last
  slice arrives, and staging is removed on finish/cancel/stop. Staging
  writes are capped at the announced total (a body that overflows it is
  refused 409 without writing past it), and an incomplete final slice
  drops staging and releases its quota hold immediately instead of
  parking it for up to 12 h. A multi-destination finalize that fails
  part-way removes the copies already written in earlier folders, so the
  send lands in every selected folder or none; completed-upload
  idempotence results are cached for the 12 h staging lifetime, bounded
  to 1024 entries (also in the legacy chunked-upload path)
- Screenshots and live frames stay in memory (Windows captures a PNG into
  a PowerShell MemoryStream, live frames are GDI/Pillow JPEG in RAM);
  other platforms capture to a temporary file removed in `finally`.
  Nothing from a screenshot or a recording is written to the PC

### 3. Denial of service

- Rate limiting per IP:
  - Upload: 10 requests / minute
  - Download: 30 requests / minute
  - General (all /api/ and /qr routes): 120 requests / minute
  - Session unlock: 5 requests / minute
  - Remote unlock: 5 requests / minute
  - Remote screenshot: 20 requests / minute
  - Remote live stream opens: 12 requests / minute, at most 4 streams
    concurrently server-wide, each capped at 30 minutes; stream writes
    time out after 12 s
  - Remote uploads: the same 10 new uploads / minute and 240 slices /
    minute per IP as regular uploads; abandoned staging slices are pruned
    after 12 h and the staging folder is deleted when the engine stops
- The per-IP rate-limiter map is bounded (4096 active IPs): stale
  entries are pruned first, and a new IP is refused when the map is full
  instead of growing without limit
- Concurrent connections are capped (96): connections over the cap are
  closed immediately instead of spawning an unbounded number of threads
- A malformed `Content-Length` (non-ASCII-digits) answers 400, never a
  500. Chunked uploads check the global quota before any slice is staged
  and reserve/release it around each write. Remote (phone) uploads check
  the announced total against the quota at offset 0, reserve the body
  against the quota before reading it, reject any slice that would push
  staging past its announced total, and reserve every destination copy
  at finalize. Any slice that overflows the announced total, or a final
  slice whose committed size is incomplete, drops staging and releases
  the reservation right away
- No fixed size limit: the optional global quota (507) is the only
  size-based refusal, and the rate limits above still apply. The request
  body is strictly bounded by Content-Length: lying about the length
  doesn't let you go past the quota reservation, and a truncated upload
  is rejected then deleted
- Uploads are read and written as a stream (64 KB chunks): a 10 GB file is
  never loaded into memory all at once
- The client IP is always the one on the TCP connection; X-Forwarded-For is
  only honored when "trust_proxy" is enabled in config.json AND the TCP
  peer is loopback (including IPv4-mapped IPv6), using only the rightmost
  valid IP literal. A LAN peer cannot spoof the header to dodge rate
  limiting or forge registry/tombstone keys

### 4. Information leaks

- No tracebacks in HTTP responses
- Generic error messages for internal errors
- The server's real paths are never exposed (see section 6)
- The `Server` header only carries `OpenDrop`, no Python version
- Every response carries the security headers `X-Content-Type-Options:
  nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store` and a
  Content-Security-Policy (`default-src 'self'`, `script-src 'self'`,
  `frame-ancestors 'none'`)
- HTML error responses are short, escaped, and carry the same security
  headers as everything else
- Remote endpoints answer only with a valid scoped token; the phone's
  destination list carries ids, a display name and the parent folder name,
  never the full path; `/api/info` carries no remote code or remote state

### 5. Routes and tokens

Truth table tested by `python -m tests.test_routes`:

| Route | Access | Note |
|---|---|---|
| `POST /api/upload` | token required | rate limit 10/min per IP |
| `GET /api/files` | token required | lists the share folder (files offered; links resolving outside are hidden) |
| `GET /api/progress` | token required | upload progress |
| `GET /api/quota` | token required | usage + global quota; `device` only for main token or paired device token |
| `GET /api/download/*` | token required | rate limit 30/min per IP |
| `GET /qr` | main token only | rate limit 120/min (the PNG embeds the main token) |
| `POST /api/session/unlock` | 6-character code | rate limit 5/min per IP, response = token |
| `GET /api/devices` | main token only | desktop device list; a session token (even code-unlocked) is refused |
| `GET /api/device/status` | token required | `associated` for any valid token; `device_token` + `share_info` only for the main token or a paired device proving its device token |
| `POST /api/device/pair` | device token | rate limit 5/min per IP, response = session token |
| `POST /api/device/prefs` | main token or paired device token | sets `share_info` on the caller's own device record; a bare registered IP or a guest session is refused |
| `POST /api/device/dissociate` | main token + `ip=`, or self with main token or own device token | removes the record, invalidates that IP's sessions (the main session survives), tombstones the device (ip + device id) so the pairing token it still stores cannot heal it back in - only an explicit re-pair or a reset clears the tombstone |
| `POST /api/device/reset` | main token only | rotates device_token, removes ALL records, invalidates their sessions (main/QR kept) |
| `POST /api/device/pairing` | main token only | opens the 60 s pairing window |
| `POST /api/settings` | main token or paired device token | language + theme, normalized then persisted to config.json; a bare registered IP or a code-unlocked guest token is refused |
| `POST /api/remote/unlock` | remote access code | rate limit 5/min per IP; response = scoped `rtoken` (8 h default), kept in memory |
| `POST /api/remote/disconnect` | rtoken | invalidates the caller's remote session |
| `GET /api/remote/info` | rtoken | live PC info, monitors, destination ids/display names (no full paths) |
| `POST /api/remote/screenshot` | rtoken | PNG bytes in memory, rate limit 20/min per IP |
| `GET /api/remote/stream` | rtoken | MJPEG live screen; 12 opens/min/IP, 4 concurrent, 30 min cap; `hq=1` selects the sharper recording profile |
| `POST /api/remote/upload` | rtoken | staged upload to selected destination ids (max 10), upload limits and global quota apply (body and announced total checked) |
| `GET /api/remote/state` | main token only | current remote code, rotation timestamp, active remote sessions |
| `POST /api/remote/rotate` | main token only | rotates the remote code and invalidates every remote session |
| `GET /api/info` | public | discovery route (ip + port) for the desktop app and the probe; the `session` block (active session count, duration) only goes out to a valid token holder, and a bad token gives 403; never any remote code/state |
| `GET /`, `/style.css`, `/app.js` | public | web interface shell, no secrets |
| `GET /ca.crt` | public | the local CA certificate (trust anchor, no secret, no private key) served as a download; tested by `tests.test_tls` |
| unknown `/api/*` route | - | 404 JSON `{"error": ..., "code": 404}` |
| unknown HTML page | - | short 404 HTML, no internal detail |

- Neither the token nor the session code shows up in HTML pages, errors, or
  `/api/info`; only `/qr` (by design) and the `POST /api/session/unlock`
  response (delivered to whoever holds the code) carry the token
- The remote code appears only in `remote.json`, the main-token-only
  `/api/remote/state`/`rotate` responses and the desktop Remote page; it
  is never in `/api/info`, `/qr` or regular responses. `remote.json` is
  separate from `config.json` like `session.json`, so config saves never
  rewrite it (tested by `tests.test_remote`)
- Device pairing state lives in `devices.json` (config folder): the
  long-lived device token, one record per paired device (IP, user agent,
  device id, `share_info`, pairing date) plus the `revoked` tombstones
  (ip + device id) left by each Disconnect, and nothing else. It is written
  only by the device registry; a config save (e.g. the language/theme from
  `POST /api/settings`) rewrites `config.json` and never touches this file
  (tested: byte-identical after a settings write). The device token
  changes only via `POST /api/device/reset` (which also clears the
  tombstones); an explicit re-pair clears the tombstones it matches.
- `config.json`, `session.json`, `devices.json` and `remote.json` are
  written atomically (temporary file then replace), the temporary copy is
  removed if the write fails, and files holding secrets (`session.json`,
  `devices.json`, `remote.json`) are created with `0600` permissions on
  POSIX.
- The download filename is encoded with an ASCII fallback first, then
  `filename*=UTF-8''...`: a non-Latin-1 name no longer breaks the header,
  and no control character (CR/LF) can be injected into it

### 6. Absolute paths

Tested by `python -m tests.test_paths`:

- The upload response only carries `filename`, `size` and `sha256`: the
  server's real path (`str(dest)`) isn't in it anymore, it only shows up in
  the server console
- `GET /api/files` only returns `{name, size}` per file
- `GET /api/progress` contains no paths (state: file, size, received, speed,
  error)
- Error messages are fixed strings (`errors.py`): no raw `OSError`, no
  stack trace, no folder path
- Disk write errors (`DiskError`) only carry the system reason
  (`[Errno 28] No space left on device`): no file or folder name, so it
  shows up neither in the 507 response nor in the error message displayed
- Server logs mask secrets: `?token=...`, `?rtoken=...`, `?code=...` and
  `?device=...` are replaced with `token=***` / `rtoken=***` /
  `code=***` / `device=***` before printing. Piping the server's output
  to a file therefore puts neither the token, the scoped remote token,
  the code nor the (long-lived) device token on disk
- The assets (`/`, `/style.css`, `/app.js`) contain no local path: the
  interface only knows relative URLs
- The receive folder and the share folder are shown in the app's Settings:
  local interface only, never served over the network
- Traces with real paths (`[OpenDrop] File received: ... -> C:\...`) go to
  the server's console/local logs, not into an HTTP response

---

## What OpenDrop does NOT protect

### Network

- Traffic is encrypted in transit: HTTPS enforced, TLS 1.2 minimum (see the
  "TLS certificate" section)
- The certificate comes from a LOCAL CA generated on your machine: no
  public authority vouches for the server's identity, and until that CA
  is installed on a device the browser shows a trust warning. An
  attacker sitting on the same network can present their own
  certificate; install the OpenDrop CA once (Settings > Security)
  rather than blindly accepting whatever certificate appears
- The token sits in the URL (?token=...): it can end up in browser history,
  bookmarks, and the server's logs
- An old http:// QR code no longer works: the server only listens on HTTPS.
  Rescan the QR code shown by the desktop app

### Authenticity

- OpenDrop doesn't check who the devices are
- Anyone with the token can send/receive files
- Access security rests on the cryptographic unpredictability of the token
  (32 random characters)
- The remote access code is a bearer secret like the session code: anyone
  who learns it while the server runs can view live PC info and the
  screen, take screenshots and send files to the configured destinations
  until it is rotated or the server stops
- Remote screenshots and live view show the whole monitor, including any
  other window content on that screen

### Data

- No encryption at rest
- The SHA-256 is computed while writing, byte by byte, over what actually
  hits the disk, and it's only handed back once the final body boundary has
  been seen: a truncated upload or a write that fails on the last block
  gives 400/507, the partial file is deleted, and no hash is returned.
  Nothing compares it automatically on the receiving side: the web interface
  displays it, the sender has to check it
- Deleted files aren't wiped irreversibly

### Filling the disk

- There is no per-file limit: without the optional quota, nothing stops
  someone from sending files until the destination disk is full
- Optional global quota on the receive folder
  (`global_quota_bytes` in config.json, in bytes; 0 or missing key =
  unlimited). Set in the app's Settings, "Global quota for the receive
  folder" field: an integer (no unit = GB, hence "500 means 500 GB") or with
  a unit (go, mo, kb, tb; "500 mo" means 500 MB), comma or period accepted,
  0 = unlimited. An unreadable value is refused (error message), never
  ignored in silence; a negative value (hand-edited config) is reset to 0,
  that is unlimited, rather than being read as a limit nothing can satisfy.
  The quota is checked against the header (Content-Length) before anything
  is received: a send that would push the total over is refused with 507
  ("Global quota reached: X used of Y") without writing any file, after
  swallowing a piece of the body so the client can actually read the message
  - The reservation is atomic (locked): two simultaneous sends can't both
    slip under the limit, one of them is refused with 507 and the total
    stays at or below the quota (tested)
  - The quota allows hitting the exact weight (comparison `>`: usage + size
    = quota passes, the next byte is refused), tested over HTTP
  - By default the quota is off: filling the disk stays possible with no
    overall limit until the user sets one
  - Every reservation is released, even when the write fails or the body is
    invalid: no phantom space goes missing
- Before saving a quota above 20% of the disk's free space, the app shows a
  warning ("Proceed at your own risk") and only saves if the user confirms
- Live tracking: the desktop app shows "usage / quota" (green while under
  the limit, red after that, refreshed every 3 s without a restart) and the
  web interface shows the same line on top of the "Send" and "Download"
  tabs. The web app hits GET /api/quota (token required, otherwise 403)
  every 5 s and after each send; the "usage_bytes" field includes uploads
  in progress (reservation included)
- No free-space check before writing: a lack of room is only caught while
  writing. The quota, for its part, only counts the files already in the
  receive folder: it says nothing about the disk space actually left, nor
  about what other folders or apps do with it
- In that case the server answers 507 (Out of disk space), deletes the
  partial file, and fails cleanly: no truncated file is left behind. Same
  goes when closing the file fails on the last block (final flush): the 507
  comes back and the hash isn't delivered
- Upload rate limiting (10/min) slows the pace down without capping the
  total volume

### Validation

- OpenDrop doesn't validate file contents
- Dangerous files (.exe, .bat, etc.) can be received
- It's on the user to check what they open

---

## TLS certificate

OpenDrop only speaks HTTPS. Two certificates are generated locally on
first launch: a local CA (`ca.crt` / `ca.key`) that acts as the trust
anchor, and a serving certificate (`server.crt` / `server.key`) signed
by that CA. A device that installs the CA once (Settings > Security, or
`GET /ca.crt`) gets a green padlock with no warning - on every visit,
every app update, every IP change. Until then, the browser shows a
trust warning the first time you connect: that's expected.

### One-click install on Windows (desktop app)

The desktop app detects the trust state of `ca.crt` while the server
runs: when the CA sits in no Windows store, the Status card shows a
"Certificate not installed" chip with an **Install** button. Clicking
it runs `certutil -user -addstore -f Root` - no admin rights, no
dialog, the same silent path mkcert uses for its own CA - and success
is only reported after a fresh detection finds the certificate in
`CurrentUser\Root` or `LocalMachine\Root`.

Safety properties:

- the install is explicit (one click) and never runs at startup;
- only the engine's OWN CA can be installed: a file whose subject is
  not `CN=OpenDrop Local CA` is refused (`foreign`), as is an
  unreadable file (`invalid`) or a missing one (`missing`);
- the detection script receives the file path and the expected subject
  through environment variables, never through string concatenation, so
  a path containing quotes or `;` cannot become shell code;
- other platforms report `unsupported` and show no chip.

### Location

- Folder: `%LOCALAPPDATA%\OpenDrop\certs\`
- Files: `ca.crt` + `ca.key` (the local CA; the key has 600
  permissions) and `server.crt` + `server.key` (the serving certificate,
  signed by that CA; its key also 600)
- Algorithm: EC P-256 keys, SHA-256. The CA is self-signed with a ~20
  year validity (BasicConstraints CA, path length 0); the serving
  certificate carries a 397-day validity
- SAN (serving certificate): `localhost`, the machine name, `127.0.0.1`,
  and the current LAN IP

### Automatic regeneration

The serving certificate is regenerated - and re-signed by the SAME
local CA - when the server starts if:

- the file is missing or unreadable,
- it expires in less than 30 days,
- the current IP is no longer in the SAN (DHCP change),
- the key no longer matches the certificate,
- it is not issued by our CA (a leftover self-signed certificate from
  an older install),
- the serverAuth EKU extension is missing (required by iOS/Safari).

The CA itself is NEVER regenerated for those reasons: only when it is
missing, unreadable or expires in less than 30 days (~20 years away).
That's exactly what keeps an installed trust working across updates,
renewals and IP changes.

### Manual regeneration

1. Quit OpenDrop (the desktop app and its server).
2. Delete the `%LOCALAPPDATA%\OpenDrop\certs\` folder.
3. Relaunch OpenDrop: new certificates are created automatically.

Deleting the folder also replaces the local CA: every device then has
to install the new anchor once again (Settings > Security).

The token, the QR code and the session code do NOT change when you
regenerate (they only change on the Reset button, the timer, or the "New
token on start" checkbox). When in doubt, rescanning the QR code shown by
the desktop app is always safe: that's the source of truth.

### First visit from a phone

Without the CA installed, the certificate brings up a warning screen.
Don't tap "Stop": accept the one from the OpenDrop machine only - or
install the CA once (Settings > Security in the page) and skip this
whole step on every future visit. The same section also unfolds a
platform trust guide, picked automatically from the user agent: on
iPhone / iPad a 4-step checklist (download the profile, install it in
Settings, enable Certificate Trust Settings, reload), on Android a
3-step one (download the certificate, install it from Settings >
Security as a CA certificate, reload - a screen lock is required, and
a Samsung variant is spelled out). A banner offers it from the very
first visit on both: the page carries the exact address, the OS itself
asks Face ID / the passcode / the screen lock at the permission steps
- no app can do those taps for you. The detection may be wrong: the
full per-OS list stays below the checklist, only reordered to lead
with the detected system, and progress is remembered per device.

Chrome / Android:

1. "Your connection is not private"
2. "Advanced"
3. "Proceed to *your-ip* (unsafe)"

Safari / iOS:

1. "This connection is not private"
2. "Show website details"
3. "Visit this website"

Firefox:

1. "The connection is not secure"
2. "Continue to this site (unsafe)"

If the serving certificate was regenerated (IP changed, expiry, certs
folder deleted), the warning comes back - unless the local CA is
installed on the device, in which case nothing changes for it.

### Picking a stable IP

The serving certificate carries your current IP. If the router hands out
a different one (DHCP), it is re-signed: devices that installed the
local CA notice nothing, devices that never did get the warning again.
To avoid the churn anyway: reserve the machine's IP in your router's
DHCP settings (fixed lease / DHCP reservation). The IP then stays the
same and the certificate stays valid until it expires (397 days).

### What the encryption covers

- Done: the URL, the token and the file contents travel encrypted across
  the LAN. Passive sniffing (tcpdump, Wireshark) only sees TLS
- Limit: no identity check by a PUBLIC authority: the certificate comes
  from a local CA. Trust it once per device (Settings > Security);
  accepting another device's certificate instead would make the
  protection pointless
- Not done: encryption at rest, nor any attestation of the identity of the
  devices holding the token

---

## Updates

The desktop application (Tauri, Rust) can fetch and install its own
updates from GitHub Releases. That code downloads a file and then
executes it, so it is held to stricter rules than the rest of the
application:

- only `GET /repos/lucas31Zz/opendrop/releases/latest` is used — never a
  branch, never a tag the client picks itself;
- the release must carry a tag matching `vX.Y.Z`; a release without a
  usable tag is ignored, whatever its title says;
- drafts and pre-releases are never offered: the endpoint already
  excludes them, and the client only reads `tag_name` — whose
  `vX.Y.Z` shape it enforces here — so no other field can talk it into
  installing something else;
- the asset is chosen for the current OS: the first `.exe` on Windows
  (falling back to the `.msi`), the `.tar.gz` on Linux — never the
  portable zip, never "first asset wins";
- that asset must carry a GitHub `digest`; a release published without
  one is never offered, and the download streams to
  `%TEMP%\opendrop-update-<tag>.<ext>` with a `.part` file kept across
  sessions so an interrupted download resumes instead of restarting;
- before anything runs, the finished file is verified against the
  published SHA-256 digest: a mismatch deletes the file and aborts; an
  unsupported digest format is refused as well (nothing is kept and
  nothing executes);
- the release metadata call runs on its own client with certificate
  verification **on** and a 15 second timeout, so an unreachable network
  stays silent instead of alarming; the desktop's calls to its own local
  engine use `https://127.0.0.1` and pin `certs/ca.crt` (system roots
  disabled, no proxy). Update asset URLs must be HTTPS, and the tag,
  digest and asset URL used by the installer are the ones accepted by the
  latest check (a forged or changed release cannot redirect the install)
- on Windows the installer is handed to the OS with elevation (`runas`,
  declining it aborts) and runs with the same `AppId` / prefix as the
  previous installation, **never** through the uninstaller (which would
  delete the configuration); on Linux the tarball is unpacked and the
  bundled `install.sh` is run through `pkexec`;
- user data lives outside the installation folder on both platforms
  (`%LOCALAPPDATA%\OpenDrop`, `~/.opendrop`), so an update cannot reach
  it, and neither your receive nor your share folder is ever touched;
- *Skip this version* is stored in the webview's `localStorage` under
  `opendrop-update-dismissed-<tag>` (it used to be `skip_version` in
  `config.json`), one key per release.
- Desktop IPC hardening: external URLs launch directly through the OS
  (`ShellExecuteW` / `xdg-open`) instead of `cmd /C start`; opening,
  renaming, deleting and put-back actions stay inside the configured
  receive/share folders with validated child names; config saves only
  accept known keys and valid values; the webview enforces a Content
  Security Policy and has no inline script or style.

An update is always opt-in: the startup check only opens the dialogue, it
never installs anything on its own.

---

## Verification

Everything above is covered by automated tests (run from the repo root,
Python 3.12, no external framework):

| Command | What it proves | Result |
|---|---|---|
| `python -m tests.test_security` | tokens, paths, origin, incomplete body, write failure, the per-request cap being gone, logs with no secrets, desktop path/URL/config validation, CSP | 61/61 |
| `python -m tests.test_routes` | route truth table (section 5) | 50/50 |
| `python -m tests.test_paths` | no absolute path in any response (section 6) | 41/41 |
| `python -m tests.test_quota` | global quota, simultaneous reservations, exact fill, 507 | 40/40 |
| `python -m tests.test_sessions` | sessions, expiration, session code, rotation through `opendrop.main`, atomic state write | 39/39 |
| `python -m tests.test_tls` | local CA + signed leaf (issuer, BasicConstraints), `/ca.crt` download, key/cert, EKU, renewal, CA stability, forced HTTPS | 29/29 |
| `python -m tests.test_server` | general routes, port already in use, TIME_WAIT probe, fast startup, upload idle window, chunked-upload staging (append rules, 409 resync, uniquify-at-rename, cancel, query-name-wins, traversal containment, idempotent final retry), connection cap | 42/42 |
| `python -m tests.test_beta` (+ `--large`) | full run-through, file batches, traversal attempts | 63/63 and 75/75 |
| `python -m tests.test_devices` | device pairing: device-token authentication, pairing quotas, `trust_proxy` loopback peer check, monotonic single-use pairing window, registry capacity refusal (409) without eviction, dedupe/heal at capacity, dissociate vs reset, revocation tombstones, atomic private registry | 127/127 |
| `python -m tests.test_zip_web` | browser zip engine: streaming ZIP64, progress/cancel, ZipCrypto round-trip verified by Python's `zipfile` | 47/47 |
| `python -m tests.test_e2e` | multi-browser UI flows against the real HTTPS server: uploads (single- and two-slice), cancel, Range resume, the `beforeunload` guard, the PWA service worker, the trust guides, the `#pair=` pairing overlay vs a desktop Disconnect | 22/22 |
| `python -m tests.test_remote` | remote code/session isolation, destination ids and 10-folder cap, staged multi-destination uploads with rollback, bounded staging past the announced total, incomplete-final-slice staging/quota drop, 12 h idempotence cache, quota enforcement, screenshots in memory, live stream + HQ profile, rate limits, log redaction, atomic private state | 280/280 |

Twelve suites, 841 checks in total (large-file `test_beta` included: 853).

### Dependency audit limits

- `cargo audit` (0.23.0) reports **0 known vulnerabilities** in
  `desktop/src-tauri/Cargo.lock`. The compatible lock-file update (Tauri
  2.13.1, tao 0.38.0, wry 0.58.2, glib 0.22.11, gtk 0.19.0, serde
  1.0.230, async-executor 1.14.1, tokio 1.55.0, cookie 0.18.4, url 2.5.9)
  cleared the earlier unmaintained/unsound/yanked warnings. Three
  unmaintained advisories remain on the Linux-only D-Bus dependency chain
  (`zbus_names 4.3.5`, `zvariant 5.15.1`, `zvariant_derive 5.15.1`);
  no compatible fixed release is available yet.
- Pillow 13.0.0 is the newest release and the upstream `ImageMath`
  advisory (CVE-2026-137940) has no fix yet. OpenDrop imports only
  `Image`, `ImageDraw` and `ImageGrab` (no `ImageMath` code path), so the
  advisory is not reachable from this codebase, but it remains listed by
  `pip-audit` until upstream ships a fix.

---

## Threat Model

| Threat | Protection | Status |
|---|---|---|
| Access with no token | Token required on every route that carries data; `/api/info` public with no secrets (see section 5) | Done |
| Request from another site | Origin (`Origin`) checked against the server's real URL: 403 otherwise | Done |
| Brute force on the session code | 6-character code (31^6), 5 tries / minute / IP, rotation on demand | Done |
| Token brute-force | 32 random characters (62^32 combinations) | Done |
| Expired token | Configurable expiration + automatic cleanup; the backup code keeps working | Done |
| Path traversal | Path validation with is_safe_path | Done |
| Filling the disk | Optional global quota (507, atomic reservation); no per-file cap | Partial |
| DoS by requests | Rate limiting per IP | Done |
| Stack trace leak | No tracebacks in responses | Done |
| Absolute path leak | Responses with no server path (upload = name + size + hash), disk errors with no path | Done |
| Secret leak in logs | `token=`, `rtoken=`, `code=` and `device=` replaced with `***` in the server logs | Done |
| Brute force on the remote code | 8-character code (31^8), 5 tries / minute / IP, rotation on demand from the desktop only | Done |
| Remote token scope/expiry | scoped `rtoken` only accepted by `/api/remote/*`, 8 h TTL in memory, rotation/disconnect invalidates | Done |
| Remote destination abuse | server-side ids only (never paths), 10-folder cap, validated before the body, staged outside destinations | Done |
| Remote capture resource use | per-IP screenshot/stream limits, 4 concurrent streams, 30 min cap, in-memory frames | Done |
| Network interception | HTTPS enforced (TLS 1.2+), certificate from the local CA | Done |
| Encryption in transit | HTTPS enforced on every API route | Done |
| Encryption at rest | Not protected | Future |
| Identity attestation | Local CA, one-time install per device (tested: not trusted by default) | Limited |
| Integrity check | SHA-256 returned only when the body is complete; displayed, no automatic comparison | Done |

---

## Reporting a vulnerability

If you find a security flaw, don't publish it anywhere public (not here,
not in an issue). Two channels, in order of preference:

1. **GitHub private form**: repo *Security* tab >
   *Report a vulnerability*. The report is encrypted and stays confidential.
2. **E-mail**: lucasbertholon1@gmail.com (subject: "OpenDrop - security").

Please include the route involved, the steps to reproduce, and any potential
impact. Reply within a few days; no retaliation against a good-faith
report.

---

## License

OpenDrop is released under the [MIT](LICENSE) license - see also
[CONTRIBUTING.md](CONTRIBUTING.md). Use it at your own risk.
