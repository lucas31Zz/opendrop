// OpenDrop desktop app (Tauri 2 + React): a frameless window and tray
// driving the real OpenDrop engine.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::collections::HashMap;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::Duration;
mod spawn;
mod trust;
mod updater;
use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{Emitter, Manager, State};

#[cfg(windows)]
#[allow(non_snake_case)]
#[link(name = "shell32")]
extern "system" {
    fn ShellExecuteW(
        hwnd: *mut std::ffi::c_void,
        lpOperation: *const u16,
        lpFile: *const u16,
        lpParameters: *const u16,
        lpDirectory: *const u16,
        nShowCmd: i32,
    ) -> *mut std::ffi::c_void;
}

#[derive(Clone, serde::Serialize)]
struct EngineInfo {
    ip: String,
    port: u16,
    token: String,
    session_code: String,
    url_upload: String,
    lang: String,
    version: String,
    download_dir: String,
    share_dir: String,
}

/// The process currently holding the configured port when the engine
/// could not bind it (PortInUseError). Surfaced to the UI so the status
/// card can name the app and offer to kill it.
#[derive(Clone, serde::Serialize)]
struct PortHolder {
    port: u16,
    pid: u32,
    name: String,
    path: String,
}

/// `Arc` fields + `Clone`: every command clones the state so it can be
/// moved into `spawn_blocking` (see `blocking`) - the blocking body then
/// owns a handle to the SAME shared mutexes the rest of the app reads.
/// What `check_updates` last offered and why it can be trusted: the
/// release tag, GitHub's sha256 digest and the exact asset URL they
/// belong to. A download request must match ALL of them - a webview can
/// no longer substitute another URL for a checked tag.
#[derive(Clone)]
struct UpdateMeta {
    tag: String,
    digest: String,
    asset_url: String,
}

#[derive(Clone)]
struct AppState {
    engine: Arc<Mutex<Option<Child>>>,
    info: Arc<Mutex<Option<EngineInfo>>>,
    /// Serializes start/stop/rotate: rapid repeated clicks used to
    /// interleave two respawns and leave `info` holding a dead token
    /// (the QR then got a 403 body instead of a PNG).
    control: Arc<Mutex<()>>,
    port_busy: Arc<Mutex<Option<PortHolder>>>,
    /// Live update download: mirrored to the UI by `update-progress`.
    update: Arc<Mutex<UpdatePhase>>,
    /// (tag, digest, asset_url) of the release check_updates last
    /// offered; BOTH `done` gates verify the finished file against this
    /// digest before it is allowed to become an installer.
    update_meta: Arc<Mutex<Option<UpdateMeta>>>,
}

// Built ONCE and deliberately leaked (OnceLock): a few MB, so no request
// ever rebuilds a client. NOTE: the UI panic was NOT this client - it was
// reqwest's debug-only wait.rs::enter() shell-runtime drop, which every
// command now avoids by running on the blocking pool (see `blocking`).
static HTTP: std::sync::OnceLock<reqwest::blocking::Client> = std::sync::OnceLock::new();

fn local_ca_cert() -> Option<reqwest::Certificate> {
    let path = config_dir().join("certs").join("ca.crt");
    let pem = std::fs::read(path).ok()?;
    reqwest::Certificate::from_pem(&pem).ok()
}

fn engine_client_builder() -> reqwest::blocking::ClientBuilder {
    // Fail closed: public roots are ALWAYS disabled for the engine client.
    // If the local CA is missing/unreadable, the resulting client trusts
    // nothing and cannot be MITM'd with a publicly-trusted cert.
    reqwest::blocking::Client::builder()
        .https_only(true)
        .no_proxy()
        .timeout(Duration::from_secs(15))
        .tls_built_in_root_certs(false)
}

fn build_engine_client(ca: Option<reqwest::Certificate>) -> reqwest::blocking::Client {
    let mut builder = engine_client_builder();
    if let Some(ca) = ca {
        builder = builder.add_root_certificate(ca);
    }
    builder.build().expect("http client")
}

fn http() -> &'static reqwest::blocking::Client {
    // The engine serves HTTPS with a certificate from its own local CA,
    // and every request carries the main token: trusting an arbitrary
    // certificate (the old danger_accept_invalid_certs) let any LAN
    // attacker on the path intercept the token. We now pin the local CA
    // itself, disable public roots for this client, and talk to
    // 127.0.0.1 so traffic never leaves the loopback interface.
    HTTP.get_or_init(|| build_engine_client(local_ca_cert()))
}

/// Downloads run on their OWN client: `http()`'s 15 s total timeout
/// would abort a 116 MB installer halfway through. Only the connect
/// step is capped here.
static HTTP_DL: std::sync::OnceLock<reqwest::blocking::Client> = std::sync::OnceLock::new();

fn http_dl() -> &'static reqwest::blocking::Client {
    HTTP_DL.get_or_init(|| {
        reqwest::blocking::Client::builder()
            .https_only(true)
            .connect_timeout(Duration::from_secs(15))
            .build()
            .expect("download client")
    })
}

/// GitHub metadata gets its OWN client, with certificate verification
/// FULLY ON. `http()` exists because the ENGINE serves a certificate
/// signed by its own local CA - trusting that for `api.github.com`
/// would let an interceptor hand us both the download URL and the
/// digest meant to check it, i.e. bypass every gate below. 15 s total,
/// same as `http()`.
static HTTP_GITHUB: std::sync::OnceLock<reqwest::blocking::Client> = std::sync::OnceLock::new();

fn http_github() -> &'static reqwest::blocking::Client {
    HTTP_GITHUB.get_or_init(|| {
        reqwest::blocking::Client::builder()
            .https_only(true)
            .connect_timeout(Duration::from_secs(15))
            .timeout(Duration::from_secs(15))
            .build()
            .expect("github client")
    })
}

/// Run a command body OFF the async workers, on Tauri's blocking pool.
/// Why: reqwest::blocking's debug-only sanity check (wait.rs::enter)
/// builds a shell tokio Runtime PER REQUEST and drops it on the calling
/// thread; on an async worker that drop panics tokio ("Cannot drop a
/// runtime in a context where blocking is not allowed"), the worker
/// dies, the command's JS promise never settles and React stops
/// re-rendering (live window, frozen UI). The blocking pool allows
/// runtime drops - and no blocking body (PowerShell spawn, 15s HTTPS
/// timeouts, engine respawn) can stall an async worker anymore.
async fn blocking<T, F>(f: F) -> Result<T, String>
where
    F: FnOnce() -> Result<T, String> + Send + 'static,
    T: Send + 'static,
{
    tauri::async_runtime::spawn_blocking(f)
        .await
        .map_err(|e| e.to_string())?
}

/// A console child of this GUI process. The app is built with subsystem
/// `windows` (no console of its own), so on Windows EVERY console child
/// would get a NEW console window - the empty one seen at engine boot,
/// and one behind every `powershell`/`cmd` service call. CREATE_NO_WINDOW
/// suppresses those windows; stdout/stderr pipes keep working.
#[cfg_attr(not(windows), allow(unused_mut))]
fn service_command(program: &str) -> Command {
    let mut cmd = Command::new(program);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    cmd
}

/// Kill the engine THIS app spawned but no longer owns: one left behind
/// by a previous run (or a `tauri dev` rebuild) still holding the
/// configured port. The filter is our own spawn line - `*opendrop.main*
/// --headless*--port*`, what `spawn::engine_command` builds - so a plain
/// console engine (no `--headless`/`--port`), or anything else holding
/// the port, is never touched. A `--headless --port N` started by hand
/// is indistinguishable from ours and does match - same command line.
/// Called before boot, and again by `spawn_engine` when the port is
/// already held.
fn reap_orphan() {
    let _ = service_command("powershell")
        .args([
            "-NoProfile",
            "-Command",
            "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | \
             Where-Object { $_.CommandLine -like '*opendrop.main*--headless*--port*' } | \
             ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }",
        ])
        .status();
}

/// Kill a whole process tree, not a single PID. The engine we spawn IS
/// the venv launcher (`venv\Scripts\python.exe`), which forwards to the
/// real interpreter as its own child: `Child::kill` and a bare
/// `Stop-Process` only signalled the launcher, and the interpreter kept
/// the configured port - the orphan that made the NEXT run's engine
/// unbootable while the port card stayed red forever.
#[cfg(windows)]
fn kill_tree(pid: u32) {
    let _ = service_command("taskkill")
        .args(["/T", "/F", "/PID", &pid.to_string()])
        .status();
}

/// Unix has no launcher layer (the venv python is a symlink): one PID,
/// one process, so killing it is killing the tree.
#[cfg(not(windows))]
fn kill_tree(pid: u32) {
    let _ = service_command("kill")
        .args(["-9", &pid.to_string()])
        .status();
}

/// Stop the engine we own AND everything below it: the tree kill first
/// (the interpreter under the launcher goes too), then `Child::kill` as
/// the fallback when taskkill itself is refused (an elevated holder a
/// medium-IL app may not open - the kill silently fails either way).
fn kill_child(child: &mut std::process::Child) {
    kill_tree(child.id());
    let _ = child.kill();
}

/// The port the engine must bind: `preferred_port` from config.json, the
/// engine's own default (8080) when missing or nonsensical. Strict — the
/// engine is started WITH `--port`, so a busy port is a loud
/// PortInUseError instead of the silent walk to preferred+1 (that walk is
/// what the CLI does; the desktop UI must show the port the user typed).
fn configured_port() -> u16 {
    read_config()
        .ok()
        .and_then(|c| c.get("preferred_port").and_then(|v| v.as_i64()))
        .filter(|p| (1..=65535).contains(p))
        .unwrap_or(8080) as u16
}

/// The process listening on `port`, when someone holds it: PID, name and
/// executable path (Get-NetTCPConnection -> Get-Process). This is what the
/// status card names when the configured port is already taken.
fn port_holder(port: u16) -> Option<PortHolder> {
    let script = format!(
        "$c = Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | \
         Select-Object -First 1; if ($c) {{ $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue; \
         if ($p) {{ [pscustomobject]@{{ pid=$p.Id; name=$p.ProcessName; path=$p.Path }} | ConvertTo-Json -Compress }} }}"
    );
    let out = service_command("powershell")
        .args(["-NoProfile", "-Command", &script])
        .output()
        .ok()?;
    let text = String::from_utf8_lossy(&out.stdout);
    let v: serde_json::Value = serde_json::from_str(text.trim()).ok()?;
    Some(PortHolder {
        port,
        pid: v["pid"].as_u64().unwrap_or(0) as u32,
        name: v["name"].as_str().unwrap_or("?").to_string(),
        path: v["path"].as_str().unwrap_or("").to_string(),
    })
}

/// Boot-time reap BY PORT, before anything is spawned. `server.pid` is
/// never consulted: the Rust side does not read that file (only the
/// engine writes it, only the installer clears it) and it is stale the
/// moment a previous run died hard. Whoever holds the configured port is
/// checked against OUR engine signature and killed as a TREE when it
/// matches - the interpreter that survived a plain kill is a GRANDCHILD
/// of the pid we spawned, so its own PID is not the one we knew. Any
/// other holder keeps the port and becomes the status card's
/// `port_busy`: a foreign server is never touched (the documented
/// reap contract).
fn reap_port_orphan() {
    let Some(h) = port_holder(configured_port()) else {
        return;
    };
    if h.pid < 5 {
        return;
    }
    let script = format!(
        "$p = Get-CimInstance Win32_Process -Filter \"ProcessId={}\"; \
         if ($p) {{ $p.CommandLine }}",
        h.pid
    );
    let cmdline = service_command("powershell")
        .args(["-NoProfile", "-Command", &script])
        .output()
        .map(|o| String::from_utf8_lossy(&o.stdout).to_lowercase())
        .unwrap_or_default();
    // The exact shape spawn::engine_command builds; anything else on the
    // port is none of our business.
    if cmdline.contains("opendrop.main") && cmdline.contains("--headless") && cmdline.contains("--port")
    {
        kill_tree(h.pid);
        // The holder is the interpreter: its waiting venv-launcher PARENT
        // is still out there (not the port holder, so the sweep above
        // never named it) - the command-line reap gets that one.
        reap_orphan();
    }
}

/// Spawn `python -m opendrop.main --headless` on the configured port and
/// read the JSON handshake it prints on stdout. If the port is held by an
/// orphan from a previous run, reap it and retry once instead of
/// panicking. When the port ends up held by anything else, remember WHO
/// so the UI can name it and offer to kill it.
fn spawn_engine(state: &AppState, rotate_token: bool) -> Result<EngineInfo, String> {
    let port = configured_port();
    match try_spawn(state, port, rotate_token) {
        ok @ Ok(_) => {
            *state.port_busy.lock().unwrap() = None;
            ok
        }
        Err(first) => {
            // Two sweeps: by port (a holder whose PID we never knew - the
            // interpreter under a dead launcher) and by command line
            // (that waiting launcher itself).
            reap_port_orphan();
            reap_orphan();
            std::thread::sleep(std::time::Duration::from_millis(700));
            match try_spawn(state, port, rotate_token) {
                ok @ Ok(_) => {
                    *state.port_busy.lock().unwrap() = None;
                    ok
                }
                Err(second) => {
                    *state.port_busy.lock().unwrap() = port_holder(port);
                    Err(format!("{first} | retry: {second}"))
                }
            }
        }
    }
}

fn try_spawn(
    state: &AppState,
    port: u16,
    rotate_token: bool,
) -> Result<EngineInfo, String> {
    // `--port <configured>`: the Settings port, honored like the desktop
    // app does (its ServerManager lets the engine read preferred_port
    // itself) - never a pinned number. The interpreter, PYTHONPATH and
    // the working directory come from `spawn`: venv first, then PATH,
    // with `<root>/src` on PYTHONPATH - the pre-1.0 desktop resolution.
    // Without it an installed bundle (no editable install) could never
    // `import opendrop`, and the engine would not start on a clean box.
    let root = spawn::project_root();
    let mut child = spawn::engine_command(&root, port, rotate_token)
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|e| format!("cannot spawn engine: {e}"))?;

    let stdout = child.stdout.take().ok_or("no stdout pipe")?;
    let mut reader = BufReader::new(stdout);

    // The handshake is the one line containing "__opendrop_info__".
    // read_line blocks on a pipe, so the reader runs on its own thread
    // and the wait is bounded by TIME (10 s per line): a stalled python
    // would otherwise wedge boot (window never opens) or the control
    // mutex forever.
    let (tx, rx) = std::sync::mpsc::channel::<String>();
    std::thread::spawn(move || {
        let mut line = String::new();
        loop {
            line.clear();
            match reader.read_line(&mut line) {
                Ok(0) | Err(_) => break,
                Ok(_) => {
                    if tx.send(std::mem::take(&mut line)).is_err() {
                        break;
                    }
                }
            }
        }
    });

    let mut version = String::new();
    let mut handshake: Option<String> = None;
    let deadline = std::time::Duration::from_secs(10);
    while let Ok(line) = rx.recv_timeout(deadline) {
        println!("[engine] {}", line.trim());
        // Banner line "OpenDrop v1.0.0", before the handshake JSON.
        let trimmed = line.trim();
        if trimmed.starts_with("OpenDrop v") {
            version = trimmed.trim_start_matches("OpenDrop v").to_string();
        }
        if line.contains("__opendrop_info__") {
            handshake = Some(line);
            break;
        }
    }
    let Some(handshake) = handshake else {
        kill_child(&mut child);
        return Err("engine printed no __opendrop_info__ handshake".into());
    };
    let v: serde_json::Value = match serde_json::from_str(&handshake) {
        Ok(v) => v,
        Err(e) => {
            kill_child(&mut child);
            return Err(format!("bad handshake: {e}"));
        }
    };
    let info = EngineInfo {
        ip: v["ip"].as_str().unwrap_or("").to_string(),
        port: v["port"].as_u64()
            .map(|p| p as u16)
            .or_else(|| v["port"].as_str().and_then(|s| s.parse().ok()))
            .unwrap_or(0),
        token: v["token"].as_str().unwrap_or("").to_string(),
        session_code: v["session_code"].as_str().unwrap_or("").to_string(),
        url_upload: v["url_upload"].as_str().unwrap_or("").to_string(),
        lang: v["lang"].as_str().unwrap_or("en").to_string(),
        version,
        download_dir: v["download_dir"].as_str().unwrap_or("").to_string(),
        share_dir: v["share_dir"].as_str().unwrap_or("").to_string(),
    };
    // Keep draining stdout (the channel stays fed) so the child never
    // blocks on a full pipe.
    std::thread::spawn(move || while rx.recv().is_ok() {});
    *state.engine.lock().unwrap() = Some(child);
    Ok(info)
}

fn base(state: &AppState) -> Result<EngineInfo, String> {
    state
        .info
        .lock()
        .unwrap()
        .clone()
        .ok_or_else(|| "engine not started".into())
}

/// Loopback base for engine HTTP calls: the server binds 0.0.0.0 and its
/// certificate carries 127.0.0.1 in the SAN, so the desktop never needs
/// to send its main token across the LAN interface.
fn engine_base(info: &EngineInfo) -> String {
    format!("https://127.0.0.1:{}", info.port)
}

#[tauri::command]
async fn engine_info(state: State<'_, AppState>) -> Result<EngineInfo, String> {
    let st = state.inner().clone();
    blocking(move || engine_info_impl(&st)).await
}

fn engine_info_impl(state: &AppState) -> Result<EngineInfo, String> {
    base(state)
}

/// One round-trip bundle of everything the home screen shows. While the
/// engine is stopped only {running:false} comes back, like the desktop's
/// UpdateUI("stopped") - plus `port_busy` (who holds the configured port)
/// so the status card can name the app and offer to kill it.
#[tauri::command]
async fn get_state(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || get_state_impl(&st)).await
}

fn get_state_impl(state: &AppState) -> Result<serde_json::Value, String> {
    let info = match state.info.lock().unwrap().clone() {
        Some(i) => i,
        None => {
            return Ok(serde_json::json!({
                "running": false,
                "port_busy": state.port_busy.lock().unwrap().clone(),
            }))
        }
    };
    let c = http();
    let root = engine_base(&info);
    let t = &info.token;

    let get = |path: &str| -> serde_json::Value {
        let url = format!("{root}{path}?token={t}");
        match c.get(&url).send() {
            Ok(r) if r.status().is_success() => {
                r.json().unwrap_or(serde_json::Value::Null)
            }
            // A 4xx/5xx body is JSON too ({"error":...}): parsing it as
            // the payload would hand the UI an empty quota/files/status.
            Ok(r) => serde_json::json!({ "error": format!("HTTP {}", r.status()) }),
            Err(e) => serde_json::json!({ "error": e.to_string() }),
        }
    };

    Ok(serde_json::json!({
        "running": true,
        "info": info,
        "api_info": get("/api/info"),
        "quota": get("/api/quota"),
        "files": get("/api/files"),
        "device": get("/api/device/status"),
    }))
}

#[tauri::command]
async fn upload_file(
    state: State<'_, AppState>,
    name: String,
    bytes: Vec<u8>,
) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || upload_file_impl(&st, name, bytes)).await
}

fn upload_file_impl(
    state: &AppState,
    name: String,
    bytes: Vec<u8>,
) -> Result<serde_json::Value, String> {
    let info = base(state)?;
    let url = format!(
        "{}/api/upload?token={}",
        engine_base(&info), info.token
    );
    let part = reqwest::blocking::multipart::Part::bytes(bytes).file_name(name);
    let form = reqwest::blocking::multipart::Form::new().part("file", part);
    let r = http()
        .post(&url)
        .multipart(form)
        .send()
        .map_err(|e| format!("upload failed: {e}"))?;
    r.json().map_err(|e| format!("upload response: {e}"))
}

/// QR PNG for the upload URL: the desktop app builds it locally with
/// QRCoder, the engine exposes the same image on GET /qr (token-gated).
#[tauri::command]
async fn get_qr(state: State<'_, AppState>) -> Result<Vec<u8>, String> {
    let st = state.inner().clone();
    blocking(move || get_qr_impl(&st)).await
}

fn get_qr_impl(state: &AppState) -> Result<Vec<u8>, String> {
    let info = base(state)?;
    let url = format!("{}/qr?token={}", engine_base(&info), info.token);
    let resp = http()
        .get(&url)
        .send()
        .map_err(|e| format!("qr fetch: {e}"))?;
    // A stale token answers 403 with a JSON body; handing that to the
    // <img> as "PNG" breaks the QR until the next restart.
    let status = resp.status();
    if !status.is_success() {
        return Err(format!("qr http {status}"));
    }
    resp.bytes()
        .map(|b| b.to_vec())
        .map_err(|e| format!("qr read: {e}"))
}

/// Start/stop/rotate the engine (bottom-bar toggle + token Reset).
/// "rotate" restarts with --rotate-token, changing token/QR/session code.
#[tauri::command]
async fn server_control(
    state: State<'_, AppState>,
    action: String,
) -> Result<Option<EngineInfo>, String> {
    let st = state.inner().clone();
    blocking(move || server_control_impl(&st, action)).await
}

fn server_control_impl(state: &AppState, action: String) -> Result<Option<EngineInfo>, String> {
    // One control at a time (see AppState::control).
    let _serial = state.control.lock().unwrap();
    let stop = |state: &AppState| {
        if let Some(mut child) = state.engine.lock().unwrap().take() {
            kill_child(&mut child);
        }
    };
    match action.as_str() {
        "stop" => {
            stop(state);
            // Give the port a beat to be released before any restart.
            std::thread::sleep(Duration::from_millis(300));
            *state.info.lock().unwrap() = None;
            Ok(None)
        }
        "start" | "rotate" => {
            stop(state);
            // Clear the old info BEFORE respawning, like save_config's
            // restart: a failed start must leave {running:false} instead
            // of a stale EngineInfo pointing at the dead engine - the UI
            // would keep claiming "Server running" and the get_state poll
            // would keep hammering a dead address forever.
            *state.info.lock().unwrap() = None;
            std::thread::sleep(Duration::from_millis(400));
            let info = spawn_engine(state, action == "rotate")?;
            *state.info.lock().unwrap() = Some(info.clone());
            Ok(Some(info))
        }
        other => Err(format!("unknown action: {other}")),
    }
}

/// Kill whatever holds the configured port (the app the status card
/// named), then re-check: Ok(true) = the port is finally free. Refuses
/// PID 0/4 (idle/system) - the recorded PID could be stale.
#[tauri::command]
async fn kill_holder(state: State<'_, AppState>) -> Result<bool, String> {
    let st = state.inner().clone();
    blocking(move || kill_holder_impl(&st)).await
}

fn kill_holder_impl(state: &AppState) -> Result<bool, String> {
    let holder = state.port_busy.lock().unwrap().clone();
    let Some(h) = holder else { return Ok(false) };
    if h.pid < 5 {
        return Err("refusing to kill that process".into());
    }
    let _ = service_command("powershell")
        .args([
            "-NoProfile",
            "-Command",
            format!("Stop-Process -Id {} -Force -ErrorAction SilentlyContinue", h.pid).as_str(),
        ])
        .status();
    // Give the socket a beat, then re-check reality instead of trusting
    // the kill: another process may have grabbed the port meanwhile.
    std::thread::sleep(Duration::from_millis(400));
    let still = port_holder(h.port);
    let freed = still.is_none();
    *state.port_busy.lock().unwrap() = still;
    Ok(freed)
}

/// Strict https URL validation for ShellExecute/browser opens: no
/// whitespace, control characters or quotes, bounded length.
fn validate_open_url(url: &str) -> Result<(), String> {
    if !url.starts_with("https://")
        || url.len() <= "https://".len()
        || url.len() > 2048
        || url.chars().any(|c| c.is_control() || c.is_whitespace() || c == '"')
    {
        return Err("only https urls".into());
    }
    Ok(())
}

/// Open a URL or a path with the OS shell handler, WITHOUT going through
/// `cmd /C start` (whose own parser treated `&`, `|`, `^` or quotes in an
/// attacker-controlled URL/path as commands). Windows uses ShellExecuteW
/// directly; other platforms spawn xdg-open as an argument vector.
#[cfg(windows)]
#[allow(non_snake_case)]
fn shell_open(target: &str) -> Result<(), String> {
    use std::os::windows::ffi::OsStrExt;
    let wide = |s: &str| -> Vec<u16> {
        std::ffi::OsStr::new(s)
            .encode_wide()
            .chain(std::iter::once(0))
            .collect()
    };
    let verb = wide("open");
    let file = wide(target);
    let result = unsafe {
        ShellExecuteW(
            std::ptr::null_mut(),
            verb.as_ptr(),
            file.as_ptr(),
            std::ptr::null(),
            std::ptr::null(),
            1, // SW_SHOWNORMAL
        )
    } as isize;
    // ShellExecute returns a value > 32 on success.
    if result <= 32 {
        return Err(format!("open failed ({result})"));
    }
    Ok(())
}

#[cfg(not(windows))]
fn shell_open(target: &str) -> Result<(), String> {
    Command::new("xdg-open")
        .arg(target)
        .spawn()
        .map(|_| ())
        .map_err(|e| format!("open: {e}"))
}

/// True when `target` (resolved, symlinks included) is `base` or lives
/// under it. Component comparison avoids sibling-prefix confusion.
fn path_within(base: &Path, target: &Path) -> bool {
    let (Ok(base), Ok(target)) = (
        std::fs::canonicalize(base),
        std::fs::canonicalize(target),
    ) else {
        return false;
    };
    let norm = |p: &Path| -> Vec<String> {
        p.components()
            .map(|c| {
                let s = c.as_os_str().to_string_lossy().to_string();
                if cfg!(windows) {
                    s.to_lowercase()
                } else {
                    s
                }
            })
            .collect()
    };
    let b = norm(&base);
    let t = norm(&target);
    !b.is_empty() && t.len() >= b.len() && t[..b.len()] == b[..]
}

/// Open an https URL in the browser (Discord button, settings links).
/// https only: the command would be a backdoor into the shell.
#[tauri::command]
async fn open_url(url: String) -> Result<(), String> {
    blocking(move || open_url_impl(url)).await
}

fn open_url_impl(url: String) -> Result<(), String> {
    validate_open_url(&url)?;
    shell_open(&url)
}

/// Open a path (folder or file) with the system handler, like the
/// desktop's Process.Start UseShellExecute. Restricted to the configured
/// OpenDrop folders so a compromised webview cannot launch arbitrary
/// files on the machine.
#[tauri::command]
async fn open_path(state: State<'_, AppState>, path: String) -> Result<(), String> {
    let st = state.inner().clone();
    blocking(move || open_path_impl(&st, path)).await
}

fn open_path_impl(state: &AppState, path: String) -> Result<(), String> {
    let mut bases: Vec<PathBuf> = Vec::new();
    if let Some(info) = state.info.lock().unwrap().clone() {
        for dir in [info.download_dir, info.share_dir] {
            if !dir.is_empty() {
                bases.push(PathBuf::from(dir));
            }
        }
    }
    if let Ok(cfg) = read_config() {
        for key in ["download_directory", "share_directory"] {
            if let Some(dir) = cfg.get(key).and_then(|v| v.as_str()) {
                if !dir.is_empty() {
                    bases.push(PathBuf::from(dir));
                }
            }
        }
    }
    // Validate AND resolve once: the canonical path is what gets handed
    // to the shell (not the raw, re-resolvable input), so a swapped
    // symlink/junction between check and launch cannot redirect it.
    let target = validate_open_path(&path, &bases)?;
    shell_open(&target.to_string_lossy())
}

/// Resolve `path` to its canonical target and require it to live inside
/// one of the allowed OpenDrop folders. Rejects control characters,
/// oversized strings, missing targets and anything outside the bases
/// (including symlinks/junctions that resolve outside them).
fn validate_open_path(path: &str, bases: &[PathBuf]) -> Result<PathBuf, String> {
    if path.is_empty()
        || path.len() > 32_767
        || path.chars().any(|c| c.is_control() || c == '\0')
    {
        return Err("invalid path".into());
    }
    let p = PathBuf::from(path);
    if !p.exists() {
        return Err(format!("missing: {path}"));
    }
    let target = std::fs::canonicalize(&p).map_err(|_| format!("missing: {path}"))?;
    if !target.is_dir() && !target.is_file() {
        return Err("invalid path".into());
    }
    if !bases.iter().any(|base| path_within(base, &target)) {
        return Err("path is outside the OpenDrop folders".into());
    }
    Ok(target)
}

#[tauri::command]
async fn copy_text(text: String) -> Result<(), String> {
    blocking(move || copy_text_impl(text)).await
}

fn copy_text_impl(text: String) -> Result<(), String> {
    // The webview clipboard API is tried first by the frontend; this is
    // the fallback for when it is unavailable.
    service_command("powershell")
        .args(["-NoProfile", "-Command", "Set-Clipboard -Value $env:OD_CLIP"])
        .env("OD_CLIP", &text)
        .status()
        .map_err(|e| format!("clipboard: {e}"))?;
    Ok(())
}

// ---------------------------------------------------------------- trust

/// Trust state of the engine's local CA (`trust.rs`): the UI polls this
/// while the server runs and only shows the install chip on
/// `untrusted`.
#[tauri::command]
async fn cert_trust_status() -> Result<trust::TrustStatus, String> {
    blocking(trust::status).await
}

/// Install the CA into `CurrentUser\Root` (certutil, no admin, no
/// dialog) and report the fresh status - the one-click fix for the
/// browser's "Not secure" badge.
#[tauri::command]
async fn cert_trust_install() -> Result<trust::TrustStatus, String> {
    blocking(trust::install).await
}

// ---------------------------------------------------------------- files

fn config_dir() -> PathBuf {
    let base = std::env::var("LOCALAPPDATA")
        .or_else(|_| std::env::var("APPDATA"))
        .unwrap_or_else(|_| {
            let home = std::env::var("HOME").unwrap_or_else(|_| ".".into());
            format!("{home}/.opendrop")
        });
    PathBuf::from(base).join("OpenDrop")
}

fn moves_path() -> PathBuf {
    config_dir().join("moves.json")
}

/// { "<path in the share folder>": "<original path>" }, same file the
/// desktop app writes (Services/MoveRegistry.cs).
fn load_moves() -> HashMap<String, String> {
    std::fs::read_to_string(moves_path())
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_default()
}

/// Atomic write next to the destination: a partially written config or
/// moves file is never left behind. The temp name is unpredictable and
/// created exclusively (`create_new`), so a pre-planted `.tmp` file or
/// symlink/junction can neither capture nor redirect the write; it is
/// removed on every failure path. Mode is 0600 on Unix (config.json and
/// remote.json hold local secrets).
fn write_atomic(path: &Path, contents: &str) -> Result<(), String> {
    let name = path
        .file_name()
        .ok_or_else(|| "invalid path".to_string())?
        .to_string_lossy()
        .to_string();
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    use rand::Rng;
    let mut rng = rand::rng();
    for _ in 0..16 {
        let nonce: u64 = rng.random();
        let tmp = parent.join(format!(
            ".{}.{}.{:016x}.tmp",
            name,
            std::process::id(),
            nonce
        ));
        let mut opts = std::fs::OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut f = match opts.open(&tmp) {
            Ok(f) => f,
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(e) => return Err(e.to_string()),
        };
        if let Err(e) = f.write_all(contents.as_bytes()).and_then(|_| f.sync_all()) {
            drop(f);
            let _ = std::fs::remove_file(&tmp);
            return Err(e.to_string());
        }
        drop(f);
        if let Err(e) = std::fs::rename(&tmp, path) {
            let _ = std::fs::remove_file(&tmp);
            return Err(e.to_string());
        }
        return Ok(());
    }
    Err("could not create a temporary file".into())
}

fn save_moves(map: &HashMap<String, String>) {
    let _ = std::fs::create_dir_all(config_dir());
    if let Ok(text) = serde_json::to_string_pretty(map) {
        let _ = write_atomic(&moves_path(), &text);
    }
}

/// One plain file name inside the share folder: no separators, no drive
/// prefix, no `..`, no control character. Every IPC file operation
/// (rename/delete/put back) must validate BOTH ends through this.
fn safe_child_name(name: &str) -> bool {
    if name.is_empty()
        || name == "."
        || name == ".."
        || name.contains('\0')
        || name.contains('/')
        || name.contains('\\')
        || name.contains(':')
        || name.chars().any(|c| c.is_control())
    {
        return false;
    }
    let mut comps = Path::new(name).components();
    matches!(
        (comps.next(), comps.next()),
        (Some(std::path::Component::Normal(_)), None)
    )
}

/// "report.pdf" then "report (2).pdf": never overwrites (UniquePath).
fn unique_path(target: &Path) -> PathBuf {
    if !target.exists() {
        return target.to_path_buf();
    }
    let stem = target
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("file")
        .to_string();
    let ext = target
        .extension()
        .and_then(|s| s.to_str())
        .map(|e| format!(".{e}"))
        .unwrap_or_default();
    let parent = target.parent().map(|p| p.to_path_buf()).unwrap_or_default();
    for i in 2..10_000 {
        let candidate = parent.join(format!("{stem} ({i}){ext}"));
        if !candidate.exists() {
            return candidate;
        }
    }
    target.to_path_buf()
}

/// The running server knows the path it serves; fall back on config.json
/// when stopped (ResolveShareDir).
fn current_share_dir(state: &AppState) -> Result<String, String> {
    if let Some(info) = state.info.lock().unwrap().clone() {
        if !info.share_dir.is_empty() {
            return Ok(info.share_dir);
        }
    }
    read_config()
        .ok()
        .and_then(|c| {
            c.get("share_directory")
                .and_then(|v| v.as_str())
                .map(|s| s.to_string())
        })
        .ok_or_else(|| "no share dir".into())
}

fn read_config() -> Result<serde_json::Value, String> {
    let path = config_dir().join("config.json");
    let text = std::fs::read_to_string(&path)
        .map_err(|e| format!("read config {}: {e}", path.display()))?;
    serde_json::from_str(&text).map_err(|e| format!("parse config: {e}"))
}

#[tauri::command]
async fn list_files(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || list_files_impl(&st)).await
}

fn list_files_impl(state: &AppState) -> Result<serde_json::Value, String> {
    let dir = current_share_dir(state)?;
    let mut files: Vec<serde_json::Value> = vec![];
    let path = PathBuf::from(&dir);

    if path.is_dir() {
        let origins = load_moves();
        let mut entries: Vec<(String, u64, String, Option<String>)> = vec![];
        for entry in std::fs::read_dir(&path).map_err(|e| e.to_string())? {
            let Ok(entry) = entry else { continue };
            let Ok(meta) = entry.metadata() else { continue };
            if !meta.is_file() {
                continue;
            }
            let full = entry.path().to_string_lossy().to_string();
            let origin = origins.get(&full).cloned();
            entries.push((
                entry.file_name().to_string_lossy().to_string(),
                meta.len(),
                full,
                origin,
            ));
        }
        entries.sort_by(|a, b| a.0.to_lowercase().cmp(&b.0.to_lowercase()));
        for (name, size, full, origin) in entries {
            files.push(serde_json::json!({
                "name": name, "size": size, "full": full,
                "origin": origin,
                "can_put_back": origin.is_some(),
            }));
        }
        Ok(serde_json::json!({ "path": dir, "missing": false, "files": files }))
    } else {
        Ok(serde_json::json!({ "path": dir, "missing": true, "files": [] }))
    }
}

#[tauri::command]
async fn rename_file(
    state: State<'_, AppState>,
    old: String,
    new: String,
) -> Result<String, String> {
    let st = state.inner().clone();
    blocking(move || rename_file_impl(&st, old, new)).await
}

fn rename_file_impl(state: &AppState, old: String, new: String) -> Result<String, String> {
    let dir = current_share_dir(state)?;
    let new = new.trim().to_string();
    const INVALID: [char; 9] = ['<', '>', '"', ':', '/', '\\', '|', '?', '*'];
    if !safe_child_name(&old)
        || !safe_child_name(&new)
        || new.is_empty()
        || new.chars().any(|c| INVALID.contains(&c))
    {
        return Ok("invalid".into());
    }
    let src = PathBuf::from(&dir).join(&old);
    let dst = PathBuf::from(&dir).join(&new);
    if !src.exists() {
        return Ok("missing".into());
    }
    // A case-only rename (a.txt -> A.txt) is legal on Windows: the
    // case-insensitive exists() would wrongly reject it (the desktop
    // allows it too, ShareFolderOps.TargetTaken).
    if dst.exists() && !old.eq_ignore_ascii_case(&new) {
        return Ok("exists".into());
    }
    std::fs::rename(&src, &dst).map_err(|e| e.to_string())?;
    // Keep the moves.json key in step so Put back still works.
    let mut moves = load_moves();
    let src_key = src.to_string_lossy().to_string();
    if let Some(origin) = moves.remove(&src_key) {
        moves.insert(dst.to_string_lossy().to_string(), origin);
        save_moves(&moves);
    }
    Ok("ok".into())
}

#[tauri::command]
async fn delete_files(state: State<'_, AppState>, names: Vec<String>) -> Result<u32, String> {
    let st = state.inner().clone();
    blocking(move || delete_files_impl(&st, names)).await
}

fn delete_files_impl(state: &AppState, names: Vec<String>) -> Result<u32, String> {
    let dir = current_share_dir(state)?;
    let mut moves = load_moves();
    let mut failed = 0u32;
    for name in names {
        if !safe_child_name(&name) {
            failed += 1;
            continue;
        }
        let full = PathBuf::from(&dir).join(&name);
        match std::fs::remove_file(&full) {
            Ok(_) => {
                moves.remove(&full.to_string_lossy().to_string());
            }
            Err(_) => failed += 1,
        }
    }
    save_moves(&moves);
    Ok(failed)
}

#[tauri::command]
async fn put_back(state: State<'_, AppState>, name: String) -> Result<String, String> {
    let st = state.inner().clone();
    blocking(move || put_back_impl(&st, name)).await
}

fn put_back_impl(state: &AppState, name: String) -> Result<String, String> {
    if !safe_child_name(&name) {
        return Err("invalid file name".into());
    }
    let dir = current_share_dir(state)?;
    let src = PathBuf::from(&dir).join(&name);
    let mut moves = load_moves();
    let src_key = src.to_string_lossy().to_string();
    let origin = moves
        .get(&src_key)
        .cloned()
        .ok_or_else(|| "no origin".to_string())?;
    let target = unique_path(Path::new(&origin));
    if let Some(parent) = target.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    std::fs::rename(&src, &target).map_err(|e| e.to_string())?;
    moves.remove(&src_key);
    save_moves(&moves);
    Ok(target.to_string_lossy().to_string())
}

/// Absolute path as .NET writes it in moves.json: no `\\?\` prefix, so
/// the desktop app's MoveRegistry keys and ours stay interchangeable.
fn norm_path(p: &Path) -> String {
    let abs = std::fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf());
    let s = abs.to_string_lossy().to_string();
    s.strip_prefix(r"\\?\").unwrap_or(&s).to_string()
}

/// Recurse a dropped folder down to the files it contains (ExpandToFiles).
fn expand_dir(dir: &Path, out: &mut Vec<PathBuf>) {
    if let Ok(entries) = std::fs::read_dir(dir) {
        for entry in entries.flatten() {
            let p = entry.path();
            if p.is_file() {
                out.push(p);
            } else if p.is_dir() {
                expand_dir(&p, out);
            }
        }
    }
}

/// Copy or move sources into the share folder (Add files + drop target).
/// Folders are expanded to the files they contain, like Explorer does.
#[tauri::command]
async fn import_files(
    state: State<'_, AppState>,
    sources: Vec<String>,
    mode: String,
) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || import_files_impl(&st, sources, mode)).await
}

fn import_files_impl(
    state: &AppState,
    sources: Vec<String>,
    mode: String,
) -> Result<serde_json::Value, String> {
    let dir = current_share_dir(state)?;
    let move_ = mode == "move";
    if std::fs::create_dir_all(&dir).is_err() {
        return Ok(serde_json::json!({"added": 0, "skipped": 0, "failed": sources.len()}));
    }

    let mut added = 0u32;
    let mut skipped = 0u32;
    let mut failed = 0u32;
    let mut moved: Vec<(String, String)> = vec![];

    for source in &sources {
        let mut files: Vec<PathBuf> = vec![];
        let src = PathBuf::from(source);
        if src.is_file() {
            files.push(src);
        } else if src.is_dir() {
            expand_dir(&src, &mut files);
        }

        for file in files {
            let full = norm_path(&file);
            let full_ref = PathBuf::from(&full);
            let Some(name) = full_ref.file_name().map(|n| n.to_string_lossy().to_string()) else {
                failed += 1;
                continue;
            };
            let target_raw = PathBuf::from(&dir).join(&name);
            // Already in the share folder: nothing to do (same full-path
            // check as the web app's upload route, case-insensitive).
            if full.eq_ignore_ascii_case(&target_raw.to_string_lossy()) {
                skipped += 1;
                continue;
            }
            let target = unique_path(&target_raw);
            let result = if move_ {
                std::fs::rename(&full, &target)
            } else {
                std::fs::copy(&full, &target).map(|_| ())
            };
            match result {
                Ok(_) => {
                    added += 1;
                    if move_ {
                        moved.push((target.to_string_lossy().to_string(), full));
                    }
                }
                Err(_) => failed += 1,
            }
        }
    }

    // Remember where each moved file came from so it can be put back.
    if !moved.is_empty() {
        let mut moves = load_moves();
        for (target, origin) in moved {
            moves.insert(target, origin);
        }
        save_moves(&moves);
    }

    Ok(serde_json::json!({"added": added, "skipped": skipped, "failed": failed}))
}

/// Native multi-select file dialog (PowerShell WinForms, no extra crate).
#[tauri::command]
async fn pick_files() -> Result<Vec<String>, String> {
    blocking(pick_files_impl).await
}

fn pick_files_impl() -> Result<Vec<String>, String> {
    let script = "Add-Type -AssemblyName System.Windows.Forms\n\
                  $d = New-Object System.Windows.Forms.OpenFileDialog\n\
                  $d.Multiselect = $true\n\
                  if ($d.ShowDialog() -eq 'OK') { $d.FileNames }";
    let out = service_command("powershell")
        .args(["-NoProfile", "-Command", script])
        .output()
        .map_err(|e| format!("dialog: {e}"))?;
    let text = String::from_utf8_lossy(&out.stdout);
    Ok(text
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.to_string())
        .collect())
}

/// Native folder picker (the settings "..." buttons).
#[tauri::command]
async fn pick_folder(title: String, initial: String) -> Result<Option<String>, String> {
    blocking(move || pick_folder_impl(title, initial)).await
}

/// Native folder picker (the settings "..." buttons): rfd renders the
/// STANDARD Windows folder dialog (IFileOpenDialog + FOS_PICKFOLDERS:
/// address bar, flat places, New folder). The PowerShell
/// FolderBrowserDialog's Win11 tree render was rejected by the author
/// ("ce truc de merde"). SelectedPath equivalent = set_directory opens
/// the picker AT the folder already configured.
fn pick_folder_impl(title: String, initial: String) -> Result<Option<String>, String> {
    let mut dialog = rfd::FileDialog::new().set_title(&title);
    if !initial.is_empty() {
        dialog = dialog.set_directory(&initial);
    }
    Ok(dialog.pick_folder().map(|p| p.to_string_lossy().into_owned()))
}

// -------------------------------------------------------------- remote

/// Same alphabet as src/opendrop/security/remote.py (no O/0, I/1, L).
const REMOTE_CODE_ALPHABET: &[u8] = b"23456789ABCDEFGHJKMNPQRSTUVWXYZ";

fn remote_state_path() -> PathBuf {
    config_dir().join("remote.json")
}

fn format_remote_code(raw: &str) -> String {
    if raw.len() <= 4 {
        raw.to_string()
    } else {
        format!("{}-{}", &raw[..4], &raw[4..])
    }
}

fn write_new_remote_file() -> serde_json::Value {
    use rand::Rng;
    let mut rng = rand::rng();
    let mut raw = String::new();
    for _ in 0..8 {
        let idx = rng.random_range(0..REMOTE_CODE_ALPHABET.len());
        raw.push(REMOTE_CODE_ALPHABET[idx] as char);
    }
    let code = format_remote_code(&raw);
    let rotated_at = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0);
    let data = serde_json::json!({"code": code, "rotated_at": rotated_at});
    let dir = config_dir();
    let _ = std::fs::create_dir_all(&dir);
    let path = remote_state_path();
    let _ = write_atomic(
        &path,
        &serde_json::to_string_pretty(&data).unwrap_or_default(),
    );
    data
}

/// Read remote.json (same shape the Python engine writes), generating and
/// persisting a code when the engine has not run yet.
fn load_or_create_remote_file() -> serde_json::Value {
    if let Ok(text) = std::fs::read_to_string(remote_state_path()) {
        if let Ok(v) = serde_json::from_str::<serde_json::Value>(&text) {
            if let Some(code) = v.get("code").and_then(|c| c.as_str()) {
                let raw: String = code
                    .chars()
                    .filter(|c| c.is_ascii_alphanumeric())
                    .collect::<String>()
                    .to_ascii_uppercase();
                if raw.len() == 8 {
                    return serde_json::json!({
                        "code": format_remote_code(&raw),
                        "rotated_at": v.get("rotated_at").and_then(|x| x.as_f64()).unwrap_or(0.0),
                    });
                }
            }
        }
    }
    write_new_remote_file()
}

/// Current remote code + how many phones are connected. Asks the running
/// engine (main token) so `active_sessions` is live; falls back to
/// remote.json when the server is stopped.
#[tauri::command]
async fn remote_state(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || remote_state_impl(&st)).await
}

fn remote_state_impl(state: &AppState) -> Result<serde_json::Value, String> {
    let info = state.info.lock().unwrap().clone();
    if let Some(info) = info {
        let url = format!(
            "{}/api/remote/state?token={}",
            engine_base(&info), info.token
        );
        if let Ok(r) = http().get(&url).send() {
            if r.status().is_success() {
                if let Ok(mut v) = r.json::<serde_json::Value>() {
                    v["running"] = serde_json::json!(true);
                    return Ok(v);
                }
            }
        }
    }
    let data = load_or_create_remote_file();
    Ok(serde_json::json!({
        "code": data.get("code").cloned().unwrap_or(serde_json::Value::Null),
        "rotated_at": data.get("rotated_at").cloned().unwrap_or(serde_json::json!(0.0)),
        "active_sessions": 0,
        "running": false,
    }))
}

/// Rotate the remote code: through the engine when running (it also kills
/// every remote session), directly in remote.json when stopped.
#[tauri::command]
async fn remote_rotate(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || remote_rotate_impl(&st)).await
}

fn remote_rotate_impl(state: &AppState) -> Result<serde_json::Value, String> {
    let info = state.info.lock().unwrap().clone();
    if let Some(info) = info {
        let url = format!(
            "{}/api/remote/rotate?token={}",
            engine_base(&info), info.token
        );
        let r = http()
            .post(&url)
            .send()
            .map_err(|e| format!("remote rotate: {e}"))?;
        let status = r.status();
        if !status.is_success() {
            return Err(format!("remote rotate: HTTP {status}"));
        }
        let mut v: serde_json::Value = r.json().map_err(|e| format!("remote rotate json: {e}"))?;
        v["running"] = serde_json::json!(true);
        return Ok(v);
    }
    let data = write_new_remote_file();
    Ok(serde_json::json!({
        "success": true,
        "code": data.get("code").cloned().unwrap_or(serde_json::Value::Null),
        "rotated_at": data.get("rotated_at").cloned().unwrap_or(serde_json::json!(0.0)),
        "active_sessions": 0,
        "running": false,
    }))
}

// ------------------------------------------------------------- settings

#[tauri::command]
async fn get_config() -> Result<serde_json::Value, String> {
    blocking(get_config_impl).await
}

fn get_config_impl() -> Result<serde_json::Value, String> {
    Ok(read_config().unwrap_or(serde_json::json!({})))
}

/// Merge the incoming keys over the existing file, never dropping the
/// keys the window does not manage (same as the desktop's save).
#[tauri::command]
async fn save_config(
    state: State<'_, AppState>,
    config: serde_json::Value,
) -> Result<(), String> {
    let st = state.inner().clone();
    blocking(move || save_config_impl(&st, config)).await
}

/// Keys the settings window is allowed to persist. The webview can only
/// merge these (validated) keys into config.json; anything else is
/// refused instead of letting a compromised page inject arbitrary
/// engine settings.
const CONFIG_KEYS: &[&str] = &[
    "language",
    "theme",
    "download_directory",
    "share_directory",
    "preferred_port",
    "global_quota_bytes",
    "generate_new_token",
    "remote_destinations",
];

const MAX_CONFIG_PATH_LEN: usize = 1024;
const MAX_REMOTE_DESTINATIONS: usize = 64;

/// A webview-proposed folder path: empty (only where the engine falls
/// back to its default) or a bounded, control-free absolute path with no
/// `..` segment. The folder picker only ever returns real absolute paths.
fn valid_config_path(value: &str, allow_empty: bool) -> bool {
    if value.is_empty() {
        return allow_empty;
    }
    if value.len() > MAX_CONFIG_PATH_LEN
        || value.chars().any(|c| c.is_control() || c == '\0')
    {
        return false;
    }
    let p = Path::new(value);
    p.is_absolute()
        && !p
            .components()
            .any(|c| matches!(c, std::path::Component::ParentDir))
}

fn valid_config_value(key: &str, value: &serde_json::Value) -> bool {
    match key {
        "language" | "theme" => value
            .as_str()
            .map(|s| !s.is_empty() && s.len() <= 32)
            .unwrap_or(false),
        "download_directory" | "share_directory" => value
            .as_str()
            .map(|s| valid_config_path(s, true))
            .unwrap_or(false),
        "preferred_port" => value
            .as_u64()
            .map(|p| (1..=65535).contains(&p))
            .unwrap_or(false),
        "global_quota_bytes" => value.as_i64().map(|n| n >= 0).unwrap_or(false),
        "generate_new_token" => value.is_boolean(),
        "remote_destinations" => value
            .as_array()
            .map(|items| {
                items.len() <= MAX_REMOTE_DESTINATIONS
                    && items
                        .iter()
                        .all(|v| v.as_str().map(|s| valid_config_path(s, false)).unwrap_or(false))
            })
            .unwrap_or(false),
        _ => false,
    }
}

fn save_config_impl(state: &AppState, config: serde_json::Value) -> Result<(), String> {
    // A language change + a running engine = restart, exactly like the
    // desktop (SettingsChanged -> RestartServerAsync): the engine reads
    // `language` from config AT BOOT ONLY, and the UI's get_state poll
    // re-adopts info.lang every round - without a restart the next poll
    // silently REVERTS the UI to the old language ("1 second of French,
    // then back to English"). The theme-only save path never sends a
    // language key, so a theme flip never restarts the server.
    let src = config
        .as_object()
        .ok_or_else(|| "invalid config: expected an object".to_string())?;
    for (k, v) in src {
        if !CONFIG_KEYS.contains(&k.as_str()) {
            return Err(format!("unknown config key: {k}"));
        }
        if !valid_config_value(k, v) {
            return Err(format!("invalid config value for {k}"));
        }
    }
    let new_lang = config
        .get("language")
        .and_then(|v| v.as_str())
        .map(str::to_string);
    let mut restart = false;
    if let Some(new_lang) = &new_lang {
        let info = state.info.lock().unwrap().clone();
        if let Some(i) = info {
            restart = i.lang != *new_lang;
        }
    }

    let mut existing = read_config().unwrap_or(serde_json::json!({}));
    if let Some(dst) = existing.as_object_mut() {
        for (k, v) in src {
            dst.insert(k.clone(), v.clone());
        }
    }
    let dir = config_dir();
    std::fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
    write_atomic(
        &dir.join("config.json"),
        &serde_json::to_string_pretty(&existing).map_err(|e| e.to_string())?,
    )?;

    if restart {
        // Same control serialization as server_control. info is cleared
        // FIRST so get_state reports running:false for the window: the
        // UI only adopts info.lang while running, so it keeps the new
        // language instead of flickering back during the respawn.
        let _serial = state.control.lock().unwrap();
        if let Some(mut child) = state.engine.lock().unwrap().take() {
            kill_child(&mut child);
        }
        *state.info.lock().unwrap() = None;
        std::thread::sleep(Duration::from_millis(300));
        let info = spawn_engine(state, false)?;
        *state.info.lock().unwrap() = Some(info);
    }
    Ok(())
}

// -------------------------------------------------------------- devices

#[tauri::command]
async fn get_devices(state: State<'_, AppState>) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || get_devices_impl(&st)).await
}

fn get_devices_impl(state: &AppState) -> Result<serde_json::Value, String> {
    let info = base(state)?;
    let base = engine_base(&info);
    // Consent: the Devices tab polls this command while it shows the QR
    // code / pairing link, so each poll holds the engine's 60 s pairing
    // window open. Pairing (including a re-pair after Disconnect) requires
    // that desktop-opened window; a browser holding the old device token
    // alone cannot register itself back.
    let pairing = http()
        .post(format!("{base}/api/device/pairing"))
        .query(&[("token", info.token.as_str())])
        .send()
        .map_err(|e| format!("devices pairing: {e}"))?;
    let pst = pairing.status();
    if !pst.is_success() {
        return Err(format!("devices pairing: HTTP {pst}"));
    }
    let r = http()
        .get(format!("{base}/api/devices"))
        .query(&[("token", info.token.as_str())])
        .send()
        .map_err(|e| format!("devices: {e}"))?;
    let st = r.status();
    if !st.is_success() {
        // The engine's error bodies are JSON too: parsing a 429 (rate
        // limit) or 401 as the payload would silently hand the UI an
        // empty device_token - the token field's "blink".
        return Err(format!("devices: HTTP {st}"));
    }
    r.json().map_err(|e| format!("devices json: {e}"))
}

#[tauri::command]
async fn device_action(
    state: State<'_, AppState>,
    action: String,
    ip: String,
) -> Result<serde_json::Value, String> {
    let st = state.inner().clone();
    blocking(move || device_action_impl(&st, action, ip)).await
}

fn device_action_impl(
    state: &AppState,
    action: String,
    ip: String,
) -> Result<serde_json::Value, String> {
    let info = base(state)?;
    let base = engine_base(&info);
    let r = match action.as_str() {
        "reset" => http()
            .post(format!("{base}/api/device/reset"))
            .query(&[("token", info.token.as_str())])
            .send(),
        "dissociate" => {
            // Only a real IP address: building the query through reqwest
            // (instead of string concatenation) also percent-encodes
            // IPv6 colons and refuses any query injection.
            let target: std::net::IpAddr = ip
                .parse()
                .map_err(|_| "invalid device ip".to_string())?;
            let ip_text = target.to_string();
            http()
                .post(format!("{base}/api/device/dissociate"))
                .query(&[("token", info.token.as_str()), ("ip", ip_text.as_str())])
                .send()
        }
        other => return Err(format!("unknown device action: {other}")),
    }
    .map_err(|e| format!("device action: {e}"))?;
    let st = r.status();
    if !st.is_success() {
        return Err(format!("device action: HTTP {st}"));
    }
    r.json().map_err(|e| format!("device json: {e}"))
}

/// Update check against the same release feed as UpdateService.cs, plus
/// what the flow needs to jump straight to installing: the Windows setup
/// asset, the finished installer and the partial download (resume).
#[derive(serde::Serialize)]
struct UpdateCheck {
    status: String, // uptodate | available | error
    version: String,
    current: String,
    asset_url: String,
    /// GitHub's `sha256:<hex>` for the chosen asset: the UI shows it and
    /// the install is refused without it.
    digest: String,
    installer: String, // path when the setup is already downloaded
    part_bytes: u64,   // bytes already on disk (the bar starts here)
}

/// Live state of the update download, mirrored to the UI by the
/// `update-progress` event (and read back by update_status on reload).
#[derive(Clone, Default, serde::Serialize)]
struct UpdatePhase {
    phase: String, // idle | downloading | done | error
    tag: String,
    downloaded: u64,
    total: u64,
    error: String,
    installer: String,
}

#[tauri::command]
async fn check_updates(state: State<'_, AppState>) -> Result<UpdateCheck, String> {
    let st = state.inner().clone();
    blocking(move || check_updates_impl(st)).await
}

fn check_updates_impl(st: AppState) -> Result<UpdateCheck, String> {
    // `http_github()`, never `http()`: this response decides WHICH file
    // is downloaded and WHICH digest it must match, so the transport
    // must be the one that verifies GitHub's certificate.
    let r = http_github()
        .get("https://api.github.com/repos/lucas31Zz/opendrop/releases/latest")
        .header("User-Agent", "opendrop")
        .send()
        .map_err(|e| format!("updates: {e}"))?;
    let v: serde_json::Value = r.json().map_err(|e| format!("updates json: {e}"))?;
    // Only `vX.Y.Z` is installable: a draft, prerelease or otherwise odd
    // tag must never reach the download-and-run path.
    let raw = v["tag_name"].as_str().unwrap_or("").trim();
    if !updater::is_release_tag(raw) {
        return Err("release tag is not vX.Y.Z".into());
    }
    let tag = raw.trim_start_matches('v').to_string();
    // The asset for THIS OS - .exe (then .msi) on Windows, the tarball on
    // Linux - never "first asset wins": the release also ships a zip.
    let (asset_url, ext) =
        updater::pick_asset(&v["assets"].to_string(), cfg!(target_os = "linux"))
            .map_err(|e| format!("updates: {e}"))?;
    // Its digest, looked up on the chosen asset: a release without one is
    // refused (pre-1.0 parity) because the download could never be
    // verified before being executed.
    let digest = v["assets"]
        .as_array()
        .and_then(|list| {
            list.iter()
                .find(|a| a["browser_download_url"].as_str() == Some(asset_url.as_str()))
        })
        .and_then(|a| a["digest"].as_str())
        .unwrap_or("")
        .to_string();
    if digest.is_empty() {
        return Err("release asset has no sha256 digest".into());
    }
    // Remembered for both `done` gates (start_update shortcut and the
    // download worker): the file is only ever handed over after hashing
    // to exactly this value, and the download URL must match this asset.
    *st.update_meta.lock().unwrap() = Some(UpdateMeta {
        tag: tag.clone(),
        digest: digest.clone(),
        asset_url: asset_url.clone(),
    });
    let (installer, part) = installer_paths(&tag, ext.trim_start_matches('.'));
    // Sweep every OTHER release's leftovers the moment a check lands: a
    // `.part` nobody will resume (the 0.16.x files sat in temp for ever)
    // and any superseded setup. Only the tag being offered survives -
    // that IS the update in progress.
    cleanup_stale_installers(&tag);
    // The version to compare against is THIS binary's, straight from the
    // manifest - never a `current` the UI scraped together. That used to
    // be the ENGINE's version, empty whenever the engine was down, so
    // every check answered "available" (a toast each launch, a green
    // button for ever) and the cleanup below could never run.
    let current = env!("CARGO_PKG_VERSION").to_string();
    // Already running this release: the setup that upgraded us here (or
    // a download a newer release has since overtaken) is dead weight -
    // and REPORTING that file is exactly what kept the green "Update
    // now" button alive for ever. It goes, and the answer is "up to
    // date", so nothing in the UI can offer to reinstall the present.
    let up_to_date = tag == current;
    if up_to_date {
        let _ = std::fs::remove_file(&installer);
        let _ = std::fs::remove_file(&part);
    }
    Ok(UpdateCheck {
        status: if up_to_date { "uptodate".into() } else { "available".into() },
        version: tag.clone(),
        current,
        asset_url,
        digest,
        installer: if !up_to_date && installer.is_file() {
            installer.display().to_string()
        } else {
            String::new()
        },
        part_bytes: if up_to_date {
            0
        } else {
            std::fs::metadata(&part).map(|m| m.len()).unwrap_or(0)
        },
    })
}

/// %TEMP%\opendrop-update-{tag}.{ext}: the finished installer and its
/// `.part` (kept across sessions - a resumed download restarts the bar
/// at whatever was already fetched).
fn installer_paths(tag: &str, ext: &str) -> (PathBuf, PathBuf) {
    let base = std::env::temp_dir().join(format!("opendrop-update-{tag}.{ext}"));
    let mut part = base.as_os_str().to_owned();
    part.push(".part");
    (base, PathBuf::from(part))
}

/// Remove every `opendrop-update-*` file in %TEMP% EXCEPT `tag`'s (the
/// release just offered): superseded downloads, a `.part` no session
/// will ever resume, the setup that upgraded us here. Runs on every
/// successful check, so the temp dir converges to at most ONE release -
/// the one the user can actually install. Directories (the Linux
/// `opendrop-update-<pid>` unpack dir) and unrelated files are skipped.
fn cleanup_stale_installers(tag: &str) {
    let Ok(entries) = std::fs::read_dir(std::env::temp_dir()) else {
        return;
    };
    let keep = format!("opendrop-update-{tag}.");
    for e in entries.flatten() {
        if !e.file_type().map(|t| t.is_file()).unwrap_or(false) {
            continue;
        }
        let name = e.file_name().to_string_lossy().to_string();
        if !name.starts_with("opendrop-update-") || name.starts_with(&keep) {
            continue;
        }
        let _ = std::fs::remove_file(e.path());
    }
}

/// Extension for the download file name, from the URL's last segment.
/// The Linux tarball is a compound extension (`.tar.gz`), which a plain
/// "after the last dot" split would cut down to `gz`.
fn asset_ext(url: &str) -> String {
    let seg = url.rsplit('/').next().unwrap_or("").to_ascii_lowercase();
    if seg.ends_with(".tar.gz") {
        return "tar.gz".into();
    }
    let ext = seg.rsplit('.').next().unwrap_or("");
    if !ext.is_empty() && ext.len() <= 6 && ext.chars().all(|c| c.is_ascii_alphanumeric()) {
        ext.to_string()
    } else {
        "exe".into()
    }
}

/// Begin (or join) the installer download. It streams on a plain thread
/// - one long body would sit on the blocking pool forever - and emits
/// `update-progress` every ~120 ms.
#[tauri::command]
async fn start_update_download(
    tag: String,
    url: String,
    state: State<'_, AppState>,
    app: tauri::AppHandle,
) -> Result<UpdatePhase, String> {
    let st = state.inner().clone();
    blocking(move || start_update_impl(st, app, tag, url)).await
}

fn start_update_impl(
    st: AppState,
    app: tauri::AppHandle,
    tag: String,
    url: String,
) -> Result<UpdatePhase, String> {
    if url.trim().is_empty() {
        return Err("no installer asset in this release".into());
    }
    let recorded = st.update_meta.lock().unwrap().clone();
    let meta = match recorded {
        Some(m) if m.tag == tag => m,
        Some(m) => {
            return Err(format!(
                "update tag {tag} does not match the checked release {}",
                m.tag
            ))
        }
        None => return Err("no release has been checked yet".into()),
    };
    // The URL is part of the checked release too: the page may not swap
    // in an arbitrary URL for a tag that has a valid digest recorded.
    if url != meta.asset_url {
        return Err("update url does not match the checked release".into());
    }
    let digest = meta.digest;
    let (final_path, part_path) = installer_paths(&tag, &asset_ext(&url));
    if final_path.is_file() {
        // Already downloaded (previous session or earlier attempt): it
        // still has to match the release digest - a file left behind by
        // an interrupted or tampered download must not be executed. Only
        // a mismatch deletes: an unusable digest never compared the
        // bytes, so it must not destroy a good file either.
        if let Err(e) = updater::verify_sha256(&final_path, &digest) {
            if e.is_mismatch() {
                let _ = std::fs::remove_file(&final_path);
            }
            let mut p = st.update.lock().unwrap();
            p.phase = "error".into();
            p.tag = tag;
            p.error = e.to_string();
            p.installer = String::new();
            return Ok(p.clone());
        }
        // Verified: the UI goes straight to the administrator check.
        let mut p = st.update.lock().unwrap();
        p.phase = "done".into();
        p.tag = tag;
        p.installer = final_path.display().to_string();
        return Ok(p.clone());
    }
    {
        let mut p = st.update.lock().unwrap();
        if p.phase == "downloading" && p.tag == tag {
            return Ok(p.clone()); // a download is already running: join it
        }
        p.phase = "downloading".into();
        p.tag = tag.clone();
        p.downloaded = std::fs::metadata(&part_path).map(|m| m.len()).unwrap_or(0);
        p.total = 0;
        p.error = String::new();
        p.installer = String::new();
    }
    let phase = st.update.clone();
    std::thread::spawn(move || download_worker(app, phase, url, final_path, part_path, digest));
    Ok(st.update.lock().unwrap().clone())
}

/// The download's thread: stream to the `.part`, rename it when whole,
/// verify it against the release digest, and only then call it done.
fn download_worker(
    app: tauri::AppHandle,
    phase: Arc<Mutex<UpdatePhase>>,
    url: String,
    final_path: PathBuf,
    part_path: PathBuf,
    digest: String,
) {
    let emit = |phase: &Arc<Mutex<UpdatePhase>>| {
        let snapshot = phase.lock().unwrap().clone();
        let _ = app.emit("update-progress", snapshot);
    };
    match download_body(&app, &phase, &url, &part_path) {
        Ok(()) => match std::fs::rename(&part_path, &final_path) {
            // Second `done` gate: the bytes on disk must hash to the
            // digest GitHub published for this asset. A mismatch deletes
            // the file, so a truncated or tampered download can never be
            // handed to the installer.
            Ok(()) => match updater::verify_sha256(&final_path, &digest) {
                Ok(()) => {
                    let mut p = phase.lock().unwrap();
                    p.phase = "done".into();
                    p.installer = final_path.display().to_string();
                    drop(p);
                    emit(&phase);
                }
                // A mismatch already deleted the file inside
                // `verify_sha256`; an unusable digest (nothing was
                // compared) leaves it in place instead of destroying a
                // file nobody has actually checked.
                Err(e) => {
                    let mut p = phase.lock().unwrap();
                    p.phase = "error".into();
                    p.error = e.to_string();
                    p.installer = String::new();
                    drop(p);
                    emit(&phase);
                }
            },
            Err(e) => {
                let mut p = phase.lock().unwrap();
                p.phase = "error".into();
                p.error = format!("finalize: {e}");
                drop(p);
                emit(&phase);
            }
        },
        Err(e) => {
            let mut p = phase.lock().unwrap();
            p.phase = "error".into();
            p.error = e;
            drop(p);
            emit(&phase);
        }
    }
}

fn download_body(
    app: &tauri::AppHandle,
    phase: &Arc<Mutex<UpdatePhase>>,
    url: &str,
    part_path: &Path,
) -> Result<(), String> {
    use std::io::{Read, Write};
    let existing = std::fs::metadata(part_path).map(|m| m.len()).unwrap_or(0);
    let mut req = http_dl().get(url);
    if existing > 0 {
        req = req.header("Range", format!("bytes={existing}-"));
    }
    let mut resp = req.send().map_err(|e| format!("download: {e}"))?;
    let status = resp.status();
    // 206 = our bytes are still good (resume); a plain 200 restarts the
    // file from scratch even when a stale `.part` is lying around.
    let resumed = if status.as_u16() == 206 {
        true
    } else if status.is_success() {
        if existing > 0 {
            let _ = std::fs::remove_file(part_path);
        }
        false
    } else {
        return Err(format!("download: HTTP {status}"));
    };
    let base = if resumed { existing } else { 0 };
    let content = resp.content_length().unwrap_or(0);
    {
        let mut p = phase.lock().unwrap();
        p.downloaded = base;
        p.total = if resumed { base + content } else { content };
    }
    let snapshot = phase.lock().unwrap().clone();
    let _ = app.emit("update-progress", snapshot);

    let mut file = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(part_path)
        .map_err(|e| format!("download open: {e}"))?;
    let mut buf = vec![0u8; 64 * 1024];
    let mut last = std::time::Instant::now();
    loop {
        let n = resp.read(&mut buf).map_err(|e| format!("download read: {e}"))?;
        if n == 0 {
            break;
        }
        file.write_all(&buf[..n]).map_err(|e| format!("download write: {e}"))?;
        phase.lock().unwrap().downloaded += n as u64;
        if last.elapsed() >= Duration::from_millis(120) {
            last = std::time::Instant::now();
            let snapshot = phase.lock().unwrap().clone();
            let _ = app.emit("update-progress", snapshot);
        }
    }
    file.flush().map_err(|e| format!("download flush: {e}"))?;
    let snapshot = phase.lock().unwrap().clone();
    let _ = app.emit("update-progress", snapshot);
    Ok(())
}

/// Phase for the UI to re-sync with after a reload (the download thread
/// lives in Rust, not in the page).
#[tauri::command]
async fn update_status(state: State<'_, AppState>) -> Result<UpdatePhase, String> {
    Ok(state.update.lock().unwrap().clone())
}

/// Hand the finished package to the OS installer. Windows delegates to
/// the detached helper (it starts the setup only once we are gone),
/// Linux unpacks the tarball and runs its install.sh under pkexec.
#[tauri::command]
async fn launch_installer(
    path: String,
    state: State<'_, AppState>,
    app: tauri::AppHandle,
) -> Result<(), String> {
    let st = state.inner().clone();
    blocking(move || launch_installer_impl(st, app, path)).await
}

/// THE last gate. The UI has two ways to reach an installer - a finished
/// download, or the "already on disk" path check_updates reported - and
/// the second one used to jump straight here, past the download gates.
/// Whatever route brought us to this path, the bytes must hash to the
/// digest of the release being installed before anything is executed.
fn launch_installer_impl(st: AppState, app: tauri::AppHandle, path: String) -> Result<(), String> {
    if !Path::new(&path).is_file() {
        return Err("installer not found".into());
    }
    let digest = st
        .update_meta
        .lock()
        .unwrap()
        .as_ref()
        .map(|m| m.digest.clone())
        .unwrap_or_default();
    if let Err(e) = updater::verify_sha256(Path::new(&path), &digest) {
        // Only a completed hash that disagreed may remove the file: when
        // the digest is missing or unusable nothing was compared, and a
        // previously verified installer must survive a reload that lost
        // the in-memory `update_meta`.
        if e.is_mismatch() {
            let _ = std::fs::remove_file(&path);
        }
        return Err(e.to_string());
    }
    run_installer(&path)?;
    // The hand-off is done: from here the helper owns the upgrade - it
    // waits for OUR exit to start the setup and relaunches this path
    // afterwards. Leaving is the point (a running exe cannot be
    // replaced), and `app.exit` runs through `run()`'s return, so the
    // exit net still kills the engine on the way out. The short delay
    // only lets the invoke resolve first, so the UI reads "installing"
    // instead of reading its own exit as a failed launch.
    std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(600));
        app.exit(0);
    });
    Ok(())
}

/// Windows: hand the setup over to a DETACHED helper - the pre-1.0
/// `UpdateService.ApplyWindows` contract, restored verbatim. The helper
/// waits for THIS process to exit (the setup cannot replace a running
/// OpenDrop.exe), runs it with the silent upgrade flags, then relaunches
/// the app from the very same path it was started from.
///
/// What was wrong before: a bare `Start-Process -Verb runas` here opened
/// the FULL wizard on top of the running app, which reads as "it
/// reinstalls everything" instead of an upgrade. The flags below are the
/// exact ones the CI and the pre-1.0 updater used; UAC comes from Inno
/// itself (`PrivilegesRequired=admin`) once we are already gone.
///
/// `spawn`, never `output()`: the helper waits for our own PID, so
/// reading its output would be waiting for ourselves (up to its 120 s
/// bound). The try/catch keeps the relaunch alive when the elevation is
/// declined or the setup cannot start, so an aborted update never leaves
/// the app closed.
///
/// The relaunch goes THROUGH the shell (`explorer.exe`): explorer runs
/// at the medium integrity level, so the restarted copy can never
/// inherit an administrator token this helper happened to carry - an
/// elevated engine was exactly the orphan no later run could kill
/// (Stop-Process from a medium-IL app is access denied). `Start-Process`
/// on the exe itself stays as the fallback when the shell refuses it.
/// The quotes around the path are built with `[char]34`, never typed as
/// `"`: a literal double quote inside a `powershell -Command` string is
/// eaten by the exe's own command-line parser before PowerShell reads it.
#[cfg(not(target_os = "linux"))]
fn run_installer(path: &str) -> Result<(), String> {
    let exe = std::env::current_exe()
        .map(|p| p.display().to_string())
        .unwrap_or_default();
    let installer = path.replace('\'', "''");
    let exe = exe.replace('\'', "''");
    let pid = std::process::id();
    let script = format!(
        "Wait-Process -Id {pid} -Timeout 120; \
         try {{ Start-Process -FilePath '{installer}' \
         -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-' \
         -Wait -ErrorAction Stop }} catch {{ }}; \
         if (Test-Path -LiteralPath '{exe}') {{ \
         $q = [char]34; \
         try {{ Start-Process -FilePath 'explorer.exe' \
         -ArgumentList ($q + '{exe}' + $q) -ErrorAction Stop }} catch {{ \
         Start-Process -FilePath '{exe}' }} }}"
    );
    service_command("powershell")
        .args([
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            &script,
        ])
        .spawn()
        .map(|_| ())
        .map_err(|e| format!("launch: {e}"))
}

/// Linux install: unpack the release tarball into a temp dir, then run
/// the bundle's own `OpenDrop/install.sh` through pkexec (it writes the
/// system locations, so it needs the admin prompt - the same hand-off the
/// pre-1.0 app made). A missing tool, a failed extract or a non-zero
/// exit is an `Err`, never a panic.
#[cfg(target_os = "linux")]
fn run_installer(path: &str) -> Result<(), String> {
    let archive = Path::new(path);
    let dir = std::env::temp_dir().join(format!("opendrop-update-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    let result = unpack_and_install(archive, &dir);
    // The extraction folder is a copy of the payload: it goes away on
    // EVERY path (installed, declined, tar failed, script missing)
    // instead of leaving a whole release behind in the temp dir.
    let _ = std::fs::remove_dir_all(&dir);
    if result.is_ok() {
        // Same hand-off as the Windows helper: the installed copy starts
        // only once THIS process is gone, otherwise the single-instance
        // plugin hands the "show" signal back to us and quits (the
        // pre-1.0 RelaunchWhenGone). A failed install stays put: the app
        // keeps running and the UI reports the error.
        relaunch_when_gone();
    }
    result
}

/// Detached shell that waits for our PID and then execs the app at the
/// same path - the restart half of the update, Linux side.
#[cfg(target_os = "linux")]
fn relaunch_when_gone() {
    let exe = match std::env::current_exe() {
        Ok(p) => p.display().to_string(),
        Err(_) => return,
    };
    let pid = std::process::id();
    let script = format!(
        "while kill -0 {pid} 2>/dev/null; do sleep 0.2; done; exec \"{exe}\""
    );
    let _ = Command::new("/bin/sh").arg("-c").arg(script).spawn();
}

#[cfg(target_os = "linux")]
fn unpack_and_install(archive: &Path, dir: &Path) -> Result<(), String> {
    std::fs::create_dir_all(dir).map_err(|e| format!("extract: {e}"))?;
    // `tar` missing (minimal distros) surfaces as a spawn error, not a
    // crash; build-tarball.sh stages the payload as `OpenDrop/...`.
    let status = Command::new("tar")
        .arg("-xzf")
        .arg(archive)
        .arg("-C")
        .arg(dir)
        .status()
        .map_err(|e| format!("tar: {e}"))?;
    if !status.success() {
        return Err(format!("tar: {status}"));
    }
    let script = dir.join("OpenDrop").join("install.sh");
    if !script.is_file() {
        return Err(format!("install.sh missing from {}", archive.display()));
    }
    let status = Command::new("pkexec")
        .arg(&script)
        .status()
        .map_err(|e| format!("pkexec: {e}"))?;
    if status.success() {
        Ok(())
    } else {
        Err(format!("install.sh: {status}"))
    }
}

// --------------------------------------------------------------- storage

/// Recurse a folder and sum the file sizes (QuotaUsage.ScanDirectory).
fn dir_size(dir: &Path) -> u64 {
    let mut total = 0u64;
    if let Ok(entries) = std::fs::read_dir(dir) {
        for entry in entries.flatten() {
            let Ok(meta) = entry.metadata() else { continue };
            if meta.is_file() {
                total += meta.len();
            } else if meta.is_dir() {
                total += dir_size(&entry.path());
            }
        }
    }
    total
}

/// The quota card data while the engine is stopped: the desktop scans the
/// download folder itself (QuotaUsage.ScanDirectory + ReadLimit), so the
/// numbers stay real with no server behind them. An optional `dir` lets
/// the settings window preview any folder without saving it first.
#[tauri::command]
async fn local_quota(dir: Option<String>) -> Result<serde_json::Value, String> {
    blocking(move || local_quota_impl(dir)).await
}

fn local_quota_impl(dir: Option<String>) -> Result<serde_json::Value, String> {
    let config = read_config().unwrap_or_else(|_| serde_json::json!({}));
    let dir = dir
        .filter(|d| !d.trim().is_empty())
        .or_else(|| {
            config
                .get("download_directory")
                .and_then(|v| v.as_str())
                .map(|s| s.to_string())
        });
    let limit = config
        .get("global_quota_bytes")
        .and_then(|v| v.as_i64())
        .unwrap_or(0);
    let usage = dir.as_deref().map(|d| dir_size(Path::new(d))).unwrap_or(0);
    Ok(serde_json::json!({ "usage_bytes": usage, "limit_bytes": limit }))
}

/// Free bytes on the drive that holds `path` (DriveInfo.AvailableFreeSpace,
/// the settings quota warning: above 20% of the free space the desktop
/// asks before saving). Unknown = 0 = no warning.
#[tauri::command]
async fn free_space(path: String) -> Result<u64, String> {
    blocking(move || free_space_impl(path)).await
}

fn free_space_impl(path: String) -> Result<u64, String> {
    let root = Path::new(&path)
        .components()
        .next()
        .map(|c| c.as_os_str().to_string_lossy().to_string())
        .unwrap_or_else(|| "C:\\".into());
    let script = format!(
        "$r = [System.IO.Path]::GetPathRoot('{}'); \
         if ([string]::IsNullOrEmpty($r)) {{ '0' }} \
         else {{ (New-Object System.IO.DriveInfo $r).AvailableFreeSpace }}",
        root.replace('\'', "''")
    );
    let out = service_command("powershell")
        .args(["-NoProfile", "-Command", &script])
        .output()
        .map_err(|e| format!("free space: {e}"))?;
    String::from_utf8_lossy(&out.stdout)
        .trim()
        .parse::<u64>()
        .map_err(|e| format!("free space parse: {e}"))
}

// -------------------------------------------------------- tray + quit

/// Tray icon id. With a tray icon, closing the window only HIDES it and
/// the engine keeps running (the desktop's cancelled `Closing`); if tray
/// creation failed this stays false and close falls back to a real close
/// (the desktop's `_trayIcon == null` case).
static TRAY_OK: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

const TRAY_ID: &str = "main-tray";

/// Bring the (possibly hidden) main window back to the front: tray click,
/// tray "Show" item, and the hand-off of a second launch (the desktop's
/// `ShowFromTray`).
fn show_main_window(app: &tauri::AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.show();
        let _ = w.unminimize();
        let _ = w.set_focus();
    }
}

fn build_tray_menu(
    app: &tauri::AppHandle,
    show: &str,
    quit: &str,
) -> tauri::Result<Menu<tauri::Wry>> {
    let show_i = MenuItem::with_id(app, "tray-show", show, true, None::<&str>)?;
    let quit_i = MenuItem::with_id(app, "tray-quit", quit, true, None::<&str>)?;
    Menu::with_items(app, &[&show_i, &PredefinedMenuItem::separator(app)?, &quit_i])
}

/// Menu labels come from the frontend (`strings.ts` via the
/// `set_tray_labels` command, pushed on mount and on every language
/// change). The tray exposes no menu getter, so rebuild the menu with the
/// new text - tray-level event handlers stay attached.
fn apply_tray_labels(app: &tauri::AppHandle, show: &str, quit: &str) {
    let Some(tray) = app.tray_by_id(TRAY_ID) else { return };
    if let Ok(menu) = build_tray_menu(app, show, quit) {
        let _ = tray.set_menu(Some(menu));
    }
}

/// Frontend -> tray menu language. Menus are main-thread objects: queue
/// the rebuild there.
#[tauri::command]
async fn set_tray_labels(app: tauri::AppHandle, show: String, quit: String) -> Result<(), String> {
    let handle = app.clone();
    app.run_on_main_thread(move || apply_tray_labels(&handle, &show, &quit))
        .map_err(|e| e.to_string())
}

/// Labels used until React pushes the real ones (a few hundred ms): FR
/// unless config.json explicitly asks for EN, like the desktop default.
fn boot_tray_labels() -> (String, String) {
    let fr = read_config()
        .ok()
        .and_then(|c| {
            c.get("language")
                .and_then(|v| v.as_str())
                .map(str::to_string)
        })
        .map(|l| l != "en")
        .unwrap_or(true);
    if fr {
        ("Afficher OpenDrop".into(), "Quitter OpenDrop".into())
    } else {
        ("Show OpenDrop".into(), "Quit OpenDrop".into())
    }
}

/// Real quit (tray menu "Quit"): kill the child engine first - the
/// desktop's `Closed -> _serverManager.Stop()` - then leave. Closing the
/// window never reaches this: it only hides.
fn quit_app(app: &tauri::AppHandle) {
    if let Some(state) = app.try_state::<AppState>() {
        if let Ok(mut engine) = state.engine.lock() {
            if let Some(mut child) = engine.take() {
                kill_child(&mut child);
            }
        }
    }
    app.exit(0);
}

/// Tray icon + menu. Left click / "Show" reopens the window, right click
/// opens the menu, "Quit" is the only path that stops the server.
fn setup_tray(app: &tauri::AppHandle) -> tauri::Result<()> {
    let (show_label, quit_label) = boot_tray_labels();
    let menu = build_tray_menu(app, &show_label, &quit_label)?;
    let Some(icon) = app.default_window_icon().cloned() else {
        // No icon to draw (the desktop's try/catch around SetupTray):
        // close stays a real close.
        return Ok(());
    };
    TrayIconBuilder::with_id(TRAY_ID)
        .icon(icon)
        .tooltip("OpenDrop")
        .menu(&menu)
        // Right click opens the menu, left click shows the window.
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id().as_ref() {
            "tray-show" => show_main_window(app),
            "tray-quit" => quit_app(app),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if matches!(
                event,
                TrayIconEvent::Click {
                    button: MouseButton::Left,
                    button_state: MouseButtonState::Up,
                    ..
                }
            ) {
                show_main_window(tray.app_handle());
            }
        })
        .build(app)?;
    TRAY_OK.store(true, std::sync::atomic::Ordering::Relaxed);
    Ok(())
}

fn main() {
    let state = AppState {
        engine: Arc::new(Mutex::new(None)),
        info: Arc::new(Mutex::new(None)),
        control: Arc::new(Mutex::new(())),
        port_busy: Arc::new(Mutex::new(None)),
        update: Arc::new(Mutex::new(UpdatePhase::default())),
        update_meta: Arc::new(Mutex::new(None)),
    };
    let boot_state = state.clone();
    // Outlives the app: the exit net below needs the engine slot once
    // `state` itself has been moved into the Builder.
    let engine = state.engine.clone();

    let app = tauri::Builder::default()
        // FIRST plugin: a second launch on this machine is detected during
        // plugin init and exits there - before the engine boot below (which
        // would otherwise reap_orphan() the FIRST instance's engine) and
        // before any window exists. Its hand-off re-shows our window.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            show_main_window(app);
        }))
        .manage(state)
        .on_window_event(|window, event| {
            // Close button = hide to tray, the engine keeps running (the
            // desktop's cancelled `Closing`). Real quit = tray "Quit".
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                if TRAY_OK.load(std::sync::atomic::Ordering::Relaxed) {
                    api.prevent_close();
                    let _ = window.hide();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            engine_info, get_state, upload_file, open_url, get_qr,
            server_control, open_path, copy_text, list_files, rename_file,
            delete_files, put_back, import_files, pick_files, pick_folder,
            get_config, save_config, get_devices, device_action, check_updates,
            local_quota, free_space, kill_holder,
            start_update_download, update_status, launch_installer,
            set_tray_labels, cert_trust_status, cert_trust_install,
            remote_state, remote_rotate
        ])
        .setup(move |app| {
            // Start the real engine BEFORE the window is created so the UI
            // has data on first paint. A busy configured port must NOT
            // panic the app: spawn_engine already recorded who holds the
            // port, so the window opens on {running:false, port_busy:...}.
            // This runs inside setup (not before the Builder) so a second
            // instance - already gone by plugin init - never reaps or
            // spawns an engine of its own.
            // Two reaps before the first spawn: BY PORT (an interpreter
            // under a dead launcher keeps the port although we never knew
            // its PID) and BY COMMAND LINE (that waiting launcher). A
            // foreign holder is left alone - spawn_engine records it as
            // port_busy for the status card instead.
            reap_port_orphan();
            reap_orphan();
            std::thread::sleep(Duration::from_millis(300));
            match spawn_engine(&boot_state, false) {
                Ok(info) => *boot_state.info.lock().unwrap() = Some(info),
                Err(e) => eprintln!("[engine] boot failed: {e}"),
            }

            let handle = app.handle();
            setup_tray(handle)?;

            // The window is kept out of the auto-create pass
            // (tauri.conf.json: create:false) so it only appears once the
            // engine is up, exactly like the boot order this had before.
            let window_config = app
                .config()
                .app
                .windows
                .iter()
                .find(|w| w.label == "main")
                .cloned()
                .ok_or("main window config missing")?;
            tauri::WebviewWindowBuilder::from_config(handle, &window_config)?.build()?;
            Ok(())
        })
        .build(tauri::generate_context!());

    // THE exit net. Only the tray "Quit" kills the child engine on the
    // way out (`quit_app`), and a `Child` is NOT killed on drop: every
    // other exit - a boot failure after setup() spawned the engine, the
    // window closed while tray creation failed, a plain app exit - used
    // to leave the Python running WITH its own console window. Taking it
    // here is a no-op when quit_app already did.
    let kill_engine = move || {
        if let Some(mut child) = engine.lock().unwrap().take() {
            kill_child(&mut child);
        }
    };
    match app {
        // Returns once the app has quit (last window closed, tray Quit).
        Ok(app) => {
            app.run(|_handle, _event| {});
            kill_engine();
        }
        Err(e) => {
            kill_engine();
            panic!("error while running tauri application: {e}");
        }
    }
}

#[cfg(test)]
mod security_tests {
    use super::*;

    fn fresh(label: &str) -> PathBuf {
        let nanos = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let dir = std::env::temp_dir().join(format!(
            "opendrop-sec-{}-{}-{}",
            std::process::id(),
            label,
            nanos
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn safe_child_name_blocks_traversal_and_separators() {
        assert!(safe_child_name("report.pdf"));
        assert!(safe_child_name("photo (2).png"));
        for bad in [
            "",
            ".",
            "..",
            "../secret.txt",
            "..\\secret.txt",
            "sub/file.txt",
            "C:\\Windows\\win.ini",
            "C:file.txt",
            "a\0b",
            "line\nbreak",
        ] {
            assert!(!safe_child_name(bad), "must reject {bad:?}");
        }
    }

    #[test]
    fn open_url_accepts_only_clean_https() {
        assert!(validate_open_url("https://discord.gg/opendrop").is_ok());
        assert!(validate_open_url("https://192.168.1.2:8080/?token=abc").is_ok());
        for bad in [
            "http://example.com",
            "javascript:alert(1)",
            "file:///C:/Windows/win.ini",
            "https://example.com/a b",
            "https://example.com/\"x",
            "https://",
            "",
        ] {
            assert!(validate_open_url(bad).is_err(), "must reject {bad:?}");
        }
    }

    #[test]
    fn config_allowlist_rejects_unknown_and_bad_types() {
        assert!(CONFIG_KEYS.contains(&"download_directory"));
        assert!(!CONFIG_KEYS.contains(&"server_path"));
        // Engine-only settings stay out of the webview's reach.
        assert!(!CONFIG_KEYS.contains(&"trust_proxy"));
        assert!(!CONFIG_KEYS.contains(&"session_expires_in"));
        assert!(!valid_config_value("trust_proxy", &serde_json::json!(false)));
        let ok = serde_json::json!("en");
        assert!(valid_config_value("language", &ok));
        assert!(valid_config_value(
            "generate_new_token",
            &serde_json::json!(false)
        ));
        let tmp = std::env::temp_dir();
        let dir_a = tmp.join("opendrop-config-a").to_string_lossy().to_string();
        let dir_b = tmp.join("opendrop-config-b").to_string_lossy().to_string();
        assert!(valid_config_value(
            "download_directory",
            &serde_json::json!(dir_a)
        ));
        assert!(valid_config_value(
            "download_directory",
            &serde_json::json!("")
        ));
        assert!(valid_config_value(
            "remote_destinations",
            &serde_json::json!([dir_a, dir_b])
        ));
        assert!(!valid_config_value("preferred_port", &serde_json::json!(0)));
        assert!(!valid_config_value(
            "preferred_port",
            &serde_json::json!(70000)
        ));
        assert!(!valid_config_value(
            "remote_destinations",
            &serde_json::json!([1, 2])
        ));
        assert!(!valid_config_value("global_quota_bytes", &serde_json::json!(-1)));
        assert!(!valid_config_value("download_directory", &serde_json::json!(5)));
        // Path caps and shape: relative, `..`, empty destinations and
        // oversized strings are refused.
        assert!(!valid_config_value(
            "download_directory",
            &serde_json::json!("relative/path")
        ));
        assert!(!valid_config_value(
            "download_directory",
            &serde_json::json!(format!("{}/../escape", dir_a))
        ));
        let too_long = format!("{}/{}", dir_a, "x".repeat(MAX_CONFIG_PATH_LEN));
        assert!(!valid_config_value(
            "download_directory",
            &serde_json::json!(too_long)
        ));
        assert!(!valid_config_value(
            "remote_destinations",
            &serde_json::json!([""])
        ));
        assert!(!valid_config_value(
            "remote_destinations",
            &serde_json::json!(["relative/path"])
        ));
        assert!(!valid_config_value(
            "remote_destinations",
            &serde_json::json!(["C:\\bad\0path"])
        ));
        let too_many: Vec<String> = (0..=MAX_REMOTE_DESTINATIONS)
            .map(|i| tmp.join(format!("dest-{i}")).to_string_lossy().to_string())
            .collect();
        assert!(!valid_config_value(
            "remote_destinations",
            &serde_json::json!(too_many)
        ));
    }

    #[test]
    fn validate_open_path_resolves_and_restricts_to_bases() {
        let root = fresh("open");
        let inside = root.join("a.txt");
        std::fs::write(&inside, b"x").unwrap();
        let nested = root.join("sub");
        std::fs::create_dir_all(&nested).unwrap();
        let outside_dir = fresh("open-outside");
        let outside_file = outside_dir.join("x.txt");
        std::fs::write(&outside_file, b"x").unwrap();
        let bases = vec![root.clone()];

        let got = validate_open_path(&inside.to_string_lossy(), &bases).unwrap();
        assert_eq!(got, std::fs::canonicalize(&inside).unwrap());
        assert!(validate_open_path(&nested.to_string_lossy(), &bases).is_ok());
        assert!(validate_open_path(&root.to_string_lossy(), &bases).is_ok());
        assert!(validate_open_path(&outside_file.to_string_lossy(), &bases).is_err());
        assert!(validate_open_path(
            &root.join("missing.txt").to_string_lossy(),
            &bases
        )
        .is_err());
        assert!(validate_open_path("bad\0path", &bases).is_err());
        assert!(validate_open_path("", &bases).is_err());

        #[cfg(unix)]
        {
            let link = root.join("escape-link");
            std::os::unix::fs::symlink(&outside_file, &link).unwrap();
            assert!(validate_open_path(&link.to_string_lossy(), &bases).is_err());
        }

        let _ = std::fs::remove_dir_all(&root);
        let _ = std::fs::remove_dir_all(&outside_dir);
    }

    #[test]
    fn write_atomic_uses_private_exclusive_temp_and_cleans_up() {
        let dir = fresh("atomic");
        let path = dir.join("config.json");
        std::fs::write(&path, "old").unwrap();
        // A pre-planted predictable sibling is never touched or followed.
        let planted = dir.join("config.json.tmp");
        std::fs::write(&planted, "planted").unwrap();

        write_atomic(&path, "new content").unwrap();
        assert_eq!(std::fs::read_to_string(&path).unwrap(), "new content");
        assert_eq!(std::fs::read_to_string(&planted).unwrap(), "planted");
        let leftovers: Vec<String> = std::fs::read_dir(&dir)
            .unwrap()
            .filter_map(|e| e.ok())
            .map(|e| e.file_name().to_string_lossy().to_string())
            .filter(|n| n.ends_with(".tmp") && n != "config.json.tmp")
            .collect();
        assert!(leftovers.is_empty(), "stray temp files: {leftovers:?}");

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = std::fs::metadata(&path).unwrap().permissions().mode();
            assert_eq!(mode & 0o077, 0, "config must stay private");
        }

        // A failed rename (target is a directory) still removes the temp.
        let target_dir = dir.join("target.json");
        std::fs::create_dir_all(&target_dir).unwrap();
        let before: Vec<String> = std::fs::read_dir(&dir)
            .unwrap()
            .filter_map(|e| e.ok())
            .map(|e| e.file_name().to_string_lossy().to_string())
            .collect();
        assert!(write_atomic(&target_dir, "x").is_err());
        let after: Vec<String> = std::fs::read_dir(&dir)
            .unwrap()
            .filter_map(|e| e.ok())
            .map(|e| e.file_name().to_string_lossy().to_string())
            .collect();
        assert_eq!(before, after, "failed rename leaked a temp file");

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn path_within_requires_real_descendant() {
        let root = fresh("within");
        let inside = root.join("a.txt");
        let nested = root.join("sub");
        let sibling = root.with_file_name(format!(
            "{}-evil",
            root.file_name().unwrap().to_string_lossy()
        ));
        let _ = std::fs::remove_dir_all(&sibling);
        std::fs::create_dir_all(&nested).unwrap();
        std::fs::write(&inside, b"x").unwrap();
        std::fs::create_dir_all(&sibling).unwrap();
        let outside_file = sibling.join("x.txt");
        std::fs::write(&outside_file, b"x").unwrap();

        assert!(path_within(&root, &inside));
        assert!(path_within(&root, &nested));
        assert!(path_within(&root, &root));
        assert!(!path_within(&root, &outside_file));
        assert!(!path_within(&root, &root.join("missing.txt")));

        let _ = std::fs::remove_dir_all(&root);
        let _ = std::fs::remove_dir_all(&sibling);
    }
}
