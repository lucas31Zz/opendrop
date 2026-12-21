"""Staging store for remote (phone) uploads.

A remote upload is received exactly like a regular chunked upload, but it
is staged OUTSIDE every destination folder and only copied into the
folders the phone selected when the last slice lands. That keeps a
half-written send out of the user's folders, lets one send target several
folders, and means a cancelled upload leaves nothing behind.

The staging root is a per-server temporary directory; ``cleanup`` removes
it when the engine stops and ``prune`` drops slices abandoned by a phone
that disappeared (no final request, no cancel).
"""
import shutil
import tempfile
import threading
import time
from pathlib import Path

from opendrop.server.errors import DiskError
from opendrop.server.multipart import open_dest_exclusive

# A single phone send may target this many folders at most.
MAX_DESTINATIONS = 10

# Abandoned staging slices are removed after this long (a slow phone can
# legitimately hold a large upload open for a while).
STAGING_MAX_AGE = 12 * 60 * 60


class RemoteUploadStore:
    def __init__(self, root: str | Path | None = None):
        self._root = (Path(root) if root is not None
                      else Path(tempfile.mkdtemp(prefix="opendrop-remote-")))
        self._root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    @property
    def root(self) -> Path:
        return self._root

    def staging_path(self, upload_id: str) -> Path:
        # upload_id is validated by the server before it ever gets here.
        return self._root / f"{upload_id}.part"

    def prune(self) -> None:
        cutoff = time.time() - STAGING_MAX_AGE
        with self._lock:
            for part in self._root.glob("*.part"):
                try:
                    if part.stat().st_mtime < cutoff:
                        part.unlink()
                except OSError:
                    pass

    def discard(self, upload_id: str) -> None:
        try:
            self.staging_path(upload_id).unlink()
        except FileNotFoundError:
            pass
        except OSError:
            # The slice's thread may still hold the file for a moment on
            # Windows: a leftover is pruned later, never a failed cancel.
            pass

    def finalize(self, upload_id: str, safe_name: str,
                 dest_dirs: list[Path]) -> list[dict]:
        """Copy the finished staging file into every selected folder.

        Each folder gets its own uniquified name (``report (2).pdf`` when
        ``report.pdf`` is already there), so two destinations can never
        overwrite anything. The staging file is removed even when one copy
        fails: the send is over either way.
        """
        staging = self.staging_path(upload_id)
        if not staging.is_file():
            raise DiskError("Cannot read the uploaded file")
        written: list[dict] = []
        try:
            for dest_dir in dest_dirs:
                try:
                    dest_dir.mkdir(parents=True, exist_ok=True)
                except OSError as e:
                    raise DiskError("Cannot create the destination folder") from e
                try:
                    with open(staging, "rb") as src:
                        claim, final_name = open_dest_exclusive(dest_dir, safe_name)
                        target = dest_dir / final_name
                        try:
                            with claim:
                                shutil.copyfileobj(src, claim, 1024 * 1024)
                        except BaseException:
                            try:
                                target.unlink()
                            except OSError:
                                pass
                            raise
                except DiskError:
                    raise
                except OSError as e:
                    raise DiskError("Cannot write the uploaded file") from e
                try:
                    size = target.stat().st_size
                except OSError:
                    size = 0
                written.append({"name": final_name, "size": size,
                                "folder": dest_dir.name or str(dest_dir)})
            return written
        finally:
            self.discard(upload_id)

    def cleanup(self) -> None:
        with self._lock:
            shutil.rmtree(self._root, ignore_errors=True)
