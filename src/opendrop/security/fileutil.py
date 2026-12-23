"""Private, atomic file writes for secrets and configuration.

Every secret file used to be written through a predictable sibling
(``name.json.tmp``) with default permissions before a ``chmod``/``replace``.
An attacker able to plant that name (symlink/junction) or read the folder in
between could capture the secret or redirect the write. ``mkstemp`` creates an
unpredictable, exclusively-owned file in the destination folder; the secret
bytes are written and the mode applied before the atomic replace.
"""
import os
import tempfile
from pathlib import Path


def atomic_write_bytes(path: str | Path, data: bytes, mode: int = 0o600) -> None:
    path = Path(path)
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.",
                                    suffix=".tmp", dir=str(parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            try:
                f.flush()
                os.fsync(f.fileno())
            except OSError:
                pass
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def atomic_write_text(path: str | Path, text: str,
                      encoding: str = "utf-8", mode: int = 0o600) -> None:
    atomic_write_bytes(path, text.encode(encoding), mode=mode)
