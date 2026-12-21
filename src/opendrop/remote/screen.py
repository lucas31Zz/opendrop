"""Remote screen enumeration and per-monitor screenshot capture.

The captured PNG is returned as bytes and sent straight back in the HTTP
response: on Windows it is built inside a PowerShell MemoryStream and
only ever crosses stdout as base64, so no screenshot file is written to
the PC at all. Other platforms use their native capture tool with a
temporary file that is removed in a ``finally`` block.
"""
import base64
import io
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path


# Live-screen stream settings: the phone asks for a 60 fps view; the
# capture loop paces itself at that rate and skips frames when the OS
# capture is slower, so latency never piles up. Frames are scaled down
# and JPEG-encoded in memory (no file ever touches disk).
STREAM_FPS = 60
STREAM_MAX_WIDTH = 1280
STREAM_JPEG_QUALITY = 55
# On-demand high-quality profile used while the phone records a clip:
# the recording is re-encoded a second time by MediaRecorder, so feeding
# it the low-bandwidth preview stream made the saved video soft and
# blocky. The live preview stays on the smooth defaults above.
STREAM_HQ_MAX_WIDTH = 1920
STREAM_HQ_JPEG_QUALITY = 82


class ScreenCaptureUnavailable(RuntimeError):
    """The OS capture call failed or returned no usable image."""


class ScreenNotFound(RuntimeError):
    """The requested monitor number does not exist."""


def _no_window() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _powershell() -> str:
    return shutil.which("powershell") or shutil.which("pwsh") or "powershell"


def _fallback_monitors() -> list[dict]:
    return [{"id": 1, "label": "Screen 1", "width": 0, "height": 0,
             "primary": True}]


def _normalize_monitors(raw: list[dict]) -> list[dict]:
    monitors = []
    for i, item in enumerate(raw, start=1):
        try:
            width = max(0, int(item.get("width") or 0))
            height = max(0, int(item.get("height") or 0))
        except (TypeError, ValueError):
            width = height = 0
        monitors.append({
            "id": i,
            "label": f"Screen {i}",
            "width": width,
            "height": height,
            "primary": bool(item.get("primary", i == 1)),
        })
    return monitors


_WINDOWS_SCREENS = None
_WINDOWS_SCREENS_AT = 0.0
_WINDOWS_SCREENS_LOCK = threading.Lock()
_WINDOWS_SCREENS_TTL = 10.0


def _windows_screens_raw() -> list[dict]:
    """Raw AllScreens list (bounds included), cached for a few seconds."""
    global _WINDOWS_SCREENS, _WINDOWS_SCREENS_AT
    now = time.monotonic()
    with _WINDOWS_SCREENS_LOCK:
        if (_WINDOWS_SCREENS is not None
                and now - _WINDOWS_SCREENS_AT < _WINDOWS_SCREENS_TTL):
            return [dict(s) for s in _WINDOWS_SCREENS]
    script = (
        "Add-Type -AssemblyName System.Windows.Forms\n"
        "$list = @()\n"
        "foreach ($s in [System.Windows.Forms.Screen]::AllScreens) {\n"
        "  $list += [pscustomobject]@{\n"
        "    primary = [bool]$s.Primary\n"
        "    x = [int]$s.Bounds.X\n"
        "    y = [int]$s.Bounds.Y\n"
        "    width = [int]$s.Bounds.Width\n"
        "    height = [int]$s.Bounds.Height\n"
        "  }\n"
        "}\n"
        "ConvertTo-Json -InputObject $list -Compress\n"
    )
    try:
        proc = subprocess.run(
            [_powershell(), "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=10, creationflags=_no_window())
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    try:
        data = json.loads(proc.stdout.decode("utf-8", errors="replace").strip()
                          or "[]")
    except (ValueError, TypeError):
        return []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    screens = [d for d in data if isinstance(d, dict)]
    if not screens:
        return []
    with _WINDOWS_SCREENS_LOCK:
        _WINDOWS_SCREENS = [dict(s) for s in screens]
        _WINDOWS_SCREENS_AT = time.monotonic()
    return screens


def _windows_monitors() -> list[dict]:
    return _normalize_monitors(_windows_screens_raw())


def monitor_rect(monitor_id: int) -> tuple[int, int, int, int]:
    """Bounding box (left, top, right, bottom) of monitor N on Windows."""
    if monitor_id < 1:
        raise ScreenNotFound()
    if os.name != "nt":
        raise ScreenCaptureUnavailable("monitor geometry unavailable")
    screens = _windows_screens_raw()
    if not screens:
        raise ScreenCaptureUnavailable("monitor enumeration failed")
    if monitor_id > len(screens):
        raise ScreenNotFound()
    item = screens[monitor_id - 1]
    try:
        x = int(item.get("x") or 0)
        y = int(item.get("y") or 0)
        width = int(item.get("width") or 0)
        height = int(item.get("height") or 0)
    except (TypeError, ValueError) as e:
        raise ScreenCaptureUnavailable("invalid monitor bounds") from e
    if width <= 0 or height <= 0:
        raise ScreenCaptureUnavailable("invalid monitor size")
    return (x, y, x + width, y + height)


def _darwin_monitors() -> list[dict]:
    try:
        proc = subprocess.run(
            ["system_profiler", "SPDisplaysDataType", "-json"],
            capture_output=True, timeout=8)
        data = json.loads(proc.stdout.decode("utf-8", errors="replace") or "{}")
        displays = (data.get("SPDisplaysDataType") or [{}])[0].get(
            "spdisplays_ndrvs") or []
    except (OSError, subprocess.SubprocessError, ValueError,
            IndexError, AttributeError):
        return []
    out = []
    for d in displays:
        if not isinstance(d, dict):
            continue
        res = str(d.get("_spdisplays_resolution")
                  or d.get("spdisplays_resolution") or "")
        m = re.search(r"(\d+)\s*x\s*(\d+)", res)
        width, height = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        out.append({"width": width, "height": height,
                    "primary": bool(d.get("spdisplays_main") == "spdisplays_yes")})
    if out and not any(d["primary"] for d in out):
        out[0]["primary"] = True
    return _normalize_monitors(out)


def _linux_monitors() -> list[dict]:
    if os.environ.get("WAYLAND_DISPLAY"):
        try:
            out = subprocess.run(["wlr-randr"], capture_output=True,
                                 timeout=5).stdout.decode("utf-8", "replace")
            mons = []
            for m in re.finditer(r"(\d+)x(\d+)", out):
                mons.append({"width": int(m.group(1)),
                             "height": int(m.group(2)),
                             "primary": False})
                if len(mons) >= 8:
                    break
            if mons:
                mons[0]["primary"] = True
                return _normalize_monitors(mons)
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        proc = subprocess.run(["xrandr", "--listmonitors"], capture_output=True,
                              timeout=5)
        text = proc.stdout.decode("utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for line in text.splitlines():
        m = re.search(r"(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)", line)
        if not m:
            continue
        out.append({"width": int(m.group(1)), "height": int(m.group(2)),
                    "primary": "*" in line.split(":", 1)[0]})
    if out and not any(d["primary"] for d in out):
        out[0]["primary"] = True
    return _normalize_monitors(out)


def list_monitors() -> list[dict]:
    """Monitors numbered 1, 2, 3... (id is the number the phone shows)."""
    if os.name == "nt":
        monitors = _windows_monitors()
    elif platform.system() == "Darwin":
        monitors = _darwin_monitors()
    else:
        monitors = _linux_monitors()
    return monitors or _fallback_monitors()


def _decode_windows_png(stdout: bytes) -> bytes:
    marker = b"OPENDROP_PNG:"
    idx = stdout.find(marker)
    if idx < 0:
        raise ScreenCaptureUnavailable("capture produced no image")
    payload = stdout[idx + len(marker):].strip()
    # Strip any accidental whitespace from console line wrapping.
    payload = b"".join(payload.split())
    try:
        data = base64.b64decode(payload, validate=True)
    except (ValueError, TypeError) as e:
        raise ScreenCaptureUnavailable("capture returned invalid data") from e
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ScreenCaptureUnavailable("capture returned a non-PNG image")
    return data


def _windows_capture(monitor_id: int) -> bytes:
    index = monitor_id - 1
    script = (
        "Add-Type -AssemblyName System.Windows.Forms\n"
        "Add-Type -AssemblyName System.Drawing\n"
        "$screens = [System.Windows.Forms.Screen]::AllScreens\n"
        f"$idx = {index}\n"
        "if ($idx -lt 0 -or $idx -ge $screens.Length) { exit 3 }\n"
        "$b = $screens[$idx].Bounds\n"
        "$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height\n"
        "$g = [System.Drawing.Graphics]::FromImage($bmp)\n"
        "try {\n"
        "  $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)\n"
        "  $ms = New-Object System.IO.MemoryStream\n"
        "  try {\n"
        "    $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)\n"
        "    [Console]::Out.Write('OPENDROP_PNG:' + "
        "[Convert]::ToBase64String($ms.ToArray()))\n"
        "  } finally { $ms.Dispose() }\n"
        "} finally { $g.Dispose(); $bmp.Dispose() }\n"
    )
    try:
        proc = subprocess.run(
            [_powershell(), "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=25, creationflags=_no_window())
    except (OSError, subprocess.SubprocessError) as e:
        raise ScreenCaptureUnavailable("capture failed") from e
    if proc.returncode == 3:
        raise ScreenNotFound()
    if proc.returncode != 0:
        raise ScreenCaptureUnavailable("capture failed")
    return _decode_windows_png(proc.stdout)


def _capture_via_tool(commands: list[list[str]], target: Path) -> bool:
    for cmd in commands:
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode == 0 and target.exists() and target.stat().st_size > 8:
            return True
    return False


def _darwin_capture(monitor_id: int) -> bytes:
    # screencapture's -D takes the display index; monitor_id is 1-based.
    fd, raw_path = tempfile.mkstemp(prefix="opendrop-shot-", suffix=".png")
    os.close(fd)
    target = Path(raw_path)
    try:
        commands = [["screencapture", "-x", "-D", str(monitor_id), "-t", "png",
                     str(target)]]
        if monitor_id == 1:
            commands.append(["screencapture", "-x", "-t", "png", str(target)])
        if not _capture_via_tool(commands, target):
            if not target.exists() or target.stat().st_size == 0:
                raise ScreenNotFound()
            raise ScreenCaptureUnavailable("capture failed")
        return target.read_bytes()
    finally:
        try:
            target.unlink()
        except OSError:
            pass


def _linux_capture(monitor_id: int) -> bytes:
    # X11: crop the root window using xrandr geometry when ImageMagick is
    # present; Wayland uses whichever portal/CLI tool is installed.
    fd, raw_path = tempfile.mkstemp(prefix="opendrop-shot-", suffix=".png")
    os.close(fd)
    target = Path(raw_path)
    try:
        commands = []
        if os.environ.get("WAYLAND_DISPLAY"):
            if shutil.which("grim"):
                commands.append(["grim", str(target)])
        if shutil.which("import"):
            commands.append(["import", "-window", "root", str(target)])
        if shutil.which("gnome-screenshot"):
            commands.append(["gnome-screenshot", "-f", str(target)])
        if shutil.which("scrot"):
            commands.append(["scrot", "-o", str(target)])
        # Try to crop to the requested monitor's xrandr geometry first.
        try:
            out = subprocess.run(["xrandr", "--listmonitors"],
                                 capture_output=True, timeout=5)
            lines = [l for l in out.stdout.decode("utf-8", "replace").splitlines()
                     if re.search(r"\d+/\d+x\d+/\d+\+-?\d+\+-?\d+", l)]
            if 0 < monitor_id <= len(lines) and shutil.which("import"):
                m = re.search(r"(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)",
                              lines[monitor_id - 1])
                if m:
                    w, h, x, y = (m.group(1), m.group(2), m.group(3), m.group(4))
                    geom = f"{w}x{h}+{x}+{y}"
                    commands.insert(0, ["import", "-window", "root", "-crop",
                                        geom, str(target)])
        except (OSError, subprocess.SubprocessError):
            pass
        if not commands:
            raise ScreenCaptureUnavailable("no screenshot tool available")
        if not _capture_via_tool(commands, target):
            raise ScreenCaptureUnavailable("capture failed")
        return target.read_bytes()
    finally:
        try:
            target.unlink()
        except OSError:
            pass


def capture_monitor(monitor_id: int) -> bytes:
    """Capture monitor number ``monitor_id`` (1-based) as PNG bytes."""
    if monitor_id < 1:
        raise ScreenNotFound()
    if os.name == "nt":
        return _windows_capture(monitor_id)
    if platform.system() == "Darwin":
        return _darwin_capture(monitor_id)
    return _linux_capture(monitor_id)


def _encode_jpeg(image, max_width: int = STREAM_MAX_WIDTH,
                 quality: int = STREAM_JPEG_QUALITY) -> bytes:
    """Scale down an RGB frame to ``max_width`` and JPEG-encode it in RAM."""
    try:
        from PIL import Image
    except ImportError as e:
        raise ScreenCaptureUnavailable("imaging unavailable") from e
    resized = None
    try:
        width, height = image.size
        if width <= 0 or height <= 0:
            raise ScreenCaptureUnavailable("empty frame")
        if max_width > 0 and width > max_width:
            new_height = max(2, int(round(height * max_width / float(width))))
            if new_height % 2:
                new_height += 1
            resample = getattr(getattr(Image, "Resampling", Image),
                               "BILINEAR", 2)
            resized = image.resize((int(max_width), new_height), resample)
            image = resized
        if image.mode != "RGB":
            converted = image.convert("RGB")
            if converted is not image:
                if resized is None:
                    resized = converted
                image = converted
        out = io.BytesIO()
        image.save(out, "JPEG", quality=max(1, min(95, int(quality))),
                   optimize=False)
        data = out.getvalue()
        if not data.startswith(b"\xff\xd8"):
            raise ScreenCaptureUnavailable("encoder returned invalid JPEG")
        return data
    except ScreenCaptureUnavailable:
        raise
    except Exception as e:
        raise ScreenCaptureUnavailable("encode failed") from e
    finally:
        if resized is not None:
            try:
                resized.close()
            except Exception:
                pass


def capture_jpeg(monitor_id: int, max_width: int = STREAM_MAX_WIDTH,
                 quality: int = STREAM_JPEG_QUALITY) -> bytes:
    """Capture monitor ``monitor_id`` as a JPEG frame for the live stream.

    Runs entirely in memory (Pillow's Windows grabber on Windows, the
    existing screenshot tool elsewhere), so no file is left on the PC.
    """
    if monitor_id < 1:
        raise ScreenNotFound()
    try:
        from PIL import Image, ImageGrab
    except ImportError as e:
        raise ScreenCaptureUnavailable("imaging unavailable") from e
    if os.name == "nt":
        bbox = monitor_rect(monitor_id)
        try:
            image = ImageGrab.grab(bbox=bbox, all_screens=True)
        except Exception as e:
            raise ScreenCaptureUnavailable("capture failed") from e
    else:
        png = capture_monitor(monitor_id)
        try:
            image = Image.open(io.BytesIO(png))
            image.load()
        except Exception as e:
            raise ScreenCaptureUnavailable("capture failed") from e
    try:
        return _encode_jpeg(image, max_width=max_width, quality=quality)
    finally:
        try:
            image.close()
        except Exception:
            pass


# ---------------------------------------------------------- live screen
# The live viewer needs a new frame every ~16 ms. Spawning a PowerShell
# process per frame is far too slow, so Windows blits the monitor straight
# into a reused 32-bit DIB section with GDI (StretchBlt does the downscale
# during the copy) and JPEG-encodes that buffer in memory. Every other
# platform falls back to the regular screenshot path, still encoded as
# JPEG in RAM.
_STRETCH_COLORONCOLOR = 3
_SRCCOPY = 0x00CC0020
_CAPTUREBLT = 0x40000000
_GDI = None


def _load_gdi():
    """Bind the Windows GDI/user32 calls once with 64-bit-safe handles."""
    global _GDI
    if _GDI is not None:
        return _GDI
    import ctypes
    from ctypes import wintypes

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER),
                    ("bmiColors", wintypes.DWORD * 3)]

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetDC.restype = wintypes.HDC
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.SetStretchBltMode.restype = ctypes.c_int
    gdi32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
    gdi32.StretchBlt.restype = wintypes.BOOL
    gdi32.StretchBlt.argtypes = [
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.DWORD]
    _GDI = {
        "ctypes": ctypes, "wintypes": wintypes, "user32": user32,
        "gdi32": gdi32, "BITMAPINFO": BITMAPINFO,
        "BITMAPINFOHEADER": BITMAPINFOHEADER,
    }
    return _GDI


class _WindowsGdiSource:
    """Reusable GDI frame source for one monitor (Windows)."""

    def __init__(self, monitor_id: int, max_width: int):
        gdi = _load_gdi()
        ctypes = gdi["ctypes"]
        user32 = gdi["user32"]
        gdi32 = gdi["gdi32"]
        self._gdi = gdi
        left, top, right, bottom = monitor_rect(monitor_id)
        src_w = max(1, right - left)
        src_h = max(1, bottom - top)
        out_w, out_h = src_w, src_h
        if max_width and max_width > 0 and out_w > max_width:
            out_w = int(max_width)
            out_h = max(2, int(round(src_h * out_w / float(src_w))))
            if out_h % 2:
                out_h += 1
        self._rect = (left, top, src_w, src_h)
        self._out = (out_w, out_h)
        self._screen = user32.GetDC(0)
        self._mem = None
        self._bmp = None
        self._old = None
        self._array = None
        if not self._screen:
            raise ScreenCaptureUnavailable("capture failed")
        try:
            self._mem = gdi32.CreateCompatibleDC(self._screen)
            if not self._mem:
                raise ScreenCaptureUnavailable("capture failed")
            bmi = gdi["BITMAPINFO"]()
            bmi.bmiHeader.biSize = ctypes.sizeof(gdi["BITMAPINFOHEADER"])
            bmi.bmiHeader.biWidth = out_w
            bmi.bmiHeader.biHeight = -out_h      # top-down rows
            bmi.bmiHeader.biPlanes = 1
            bmi.bmiHeader.biBitCount = 32
            bmi.bmiHeader.biCompression = 0      # BI_RGB
            bits = ctypes.c_void_p()
            self._bmp = gdi32.CreateDIBSection(
                self._mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
            if not self._bmp or not bits.value:
                raise ScreenCaptureUnavailable("capture failed")
            self._old = gdi32.SelectObject(self._mem, self._bmp)
            gdi32.SetStretchBltMode(self._mem, _STRETCH_COLORONCOLOR)
            self._array = (ctypes.c_ubyte * (out_w * out_h * 4)).from_address(
                bits.value)
        except Exception as e:
            self.close()
            if isinstance(e, ScreenCaptureUnavailable):
                raise
            raise ScreenCaptureUnavailable("capture failed") from e

    def capture(self, quality: int = STREAM_JPEG_QUALITY) -> bytes:
        from PIL import Image
        gdi32 = self._gdi["gdi32"]
        out_w, out_h = self._out
        left, top, src_w, src_h = self._rect
        ok = gdi32.StretchBlt(
            self._mem, 0, 0, out_w, out_h, self._screen,
            left, top, src_w, src_h, _SRCCOPY | _CAPTUREBLT)
        if not ok:
            raise ScreenCaptureUnavailable("capture failed")
        image = Image.frombuffer("RGB", (out_w, out_h), self._array,
                                 "raw", "BGRX", 0, 1)
        try:
            # The DIB was already sized to max_width: encode only.
            return _encode_jpeg(image, max_width=0, quality=quality)
        finally:
            try:
                image.close()
            except Exception:
                pass

    def close(self) -> None:
        gdi32 = self._gdi["gdi32"]
        user32 = self._gdi["user32"]
        try:
            if self._mem and self._old:
                gdi32.SelectObject(self._mem, self._old)
        except Exception:
            pass
        try:
            if self._bmp:
                gdi32.DeleteObject(self._bmp)
        except Exception:
            pass
        try:
            if self._mem:
                gdi32.DeleteDC(self._mem)
        except Exception:
            pass
        try:
            if self._screen:
                user32.ReleaseDC(0, self._screen)
        except Exception:
            pass
        self._old = self._bmp = self._mem = self._screen = None
        self._array = None


class _PillowSource:
    """Fallback frame source: Pillow grab / native capture per frame."""

    def __init__(self, monitor_id: int, max_width: int):
        self._monitor = monitor_id
        self._max_width = max_width

    def capture(self, quality: int = STREAM_JPEG_QUALITY) -> bytes:
        return capture_jpeg(self._monitor, max_width=self._max_width,
                            quality=quality)

    def close(self) -> None:
        pass


def _open_frame_source(monitor_id: int, max_width: int):
    if monitor_id < 1:
        raise ScreenNotFound()
    if os.name == "nt":
        try:
            return _WindowsGdiSource(monitor_id, max_width)
        except ScreenNotFound:
            raise
        except ScreenCaptureUnavailable:
            pass  # GDI setup failed: Pillow's grabber still works.
    return _PillowSource(monitor_id, max_width)


def iter_jpeg_frames(monitor_id: int, fps: int = STREAM_FPS,
                     max_width: int = STREAM_MAX_WIDTH,
                     quality: int = STREAM_JPEG_QUALITY,
                     should_stop=None):
    """Yield JPEG frames of monitor ``monitor_id`` at up to ``fps``.

    The first frame is captured before the first yield so an invalid
    monitor or unavailable capture surfaces before HTTP headers go out.
    When capture is slower than the requested rate the loop never sleeps
    (no latency pile-up, it simply emits frames as fast as they come);
    when it is faster it paces at ``fps``. Capture handles are released
    when the generator finishes or is closed.
    """
    if monitor_id < 1:
        raise ScreenNotFound()
    source = _open_frame_source(monitor_id, max_width)
    interval = 1.0 / max(1, min(120, int(fps or STREAM_FPS)))
    deadline = time.monotonic()
    try:
        while True:
            if should_stop is not None and should_stop():
                return
            frame = source.capture(quality=quality)
            yield frame
            if should_stop is not None and should_stop():
                return
            now = time.monotonic()
            deadline += interval
            if deadline > now:
                time.sleep(deadline - now)
            elif now - deadline > interval:
                deadline = now
    finally:
        try:
            source.close()
        except Exception:
            pass
