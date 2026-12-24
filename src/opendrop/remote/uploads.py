"""Staging store for remote (phone) uploads.

A remote upload is received exactly like a regular chunked upload, but it
is staged OUTSIDE every destination folder and only copied into the
folders the phone selected when the last slice lands. That keeps a
half-written send out of the user's folders, lets one send target several
folders, and means a cancelled upload leaves nothing behind.

The staging root is a per-server temporary directory; ``cleanup`` removes
it when the engine stops and ``prune`` drops uploads abandoned by a phone
that disappeared (no final request, no cancel).

Security/accounting invariants:
- Each upload is owned by the remote session (rtoken) that started it:
  another session can neither cancel, continue nor finalize it.
- The full destination cost (total * copies) is reserved against the
  global quota at offset 0 and held until finalize/cancel/expiry; the
  per-slice body reservation is only the excess over that hold.
- All work on one upload id is serialized; a completed upload caches its
  result for the whole staging lifetime so a retried final slice answers
  the same JSON instead of copying the file a second time.
- Every failure path (quota refusal, oversized slice, incomplete final
  slice, finalize error) releases the reservation and removes the staging
  file; a finalize that fails part-way rolls back the copies it already
  wrote in the other destination folders.
"""
import copy
import shutil
import tempfile
import threading
import time
from pathlib import Path

from opendrop.server.errors import DiskError
from opendrop.server.multipart import open_dest_exclusive

# A single phone send may target this many folders at most.
MAX_DESTINATIONS = 10

# Abandoned staging uploads are removed after this long (a slow phone can
# legitimately hold a large upload open for a while).
STAGING_MAX_AGE = 12 * 60 * 60

# Idempotent final-slice retries: remember completed results for as long
# as an active send can legitimately wait (STAGING_MAX_AGE), bounded in
# count so memory cannot grow without limit.
COMPLETED_TTL = float(STAGING_MAX_AGE)
COMPLETED_MAX = 1024

_LOCK_STRIPES = 64


class UploadAccessError(Exception):
    """The upload id belongs to another remote session."""


class _UploadRecord:
    __slots__ = ("owner", "total", "reserved", "created_at", "last_activity")

    def __init__(self, owner: str, total: int):
        self.owner = owner
        self.total = max(0, int(total))
        self.reserved = 0
        self.created_at = time.time()
        self.last_activity = self.created_at


class RemoteUploadStore:
    def __init__(self, root: str | Path | None = None, quota=None):
        self._root = (Path(root) if root is not None
                      else Path(tempfile.mkdtemp(prefix="opendrop-remote-")))
        self._root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        # Striped re-entrant locks: serialize every slice/finalize/cancel of
        # one upload id without leaking a lock object per attacker-chosen id.
        self._locks = [threading.RLock() for _ in range(_LOCK_STRIPES)]
        self._active: dict[str, _UploadRecord] = {}
        # upload_id -> (owner, result, monotonic completion timestamp)
        self._completed: dict[str, tuple[str, dict, float]] = {}
        self.quota = quota

    def lock(self, upload_id: str) -> threading.RLock:
        return self._locks[hash(upload_id) % _LOCK_STRIPES]

    @property
    def root(self) -> Path:
        return self._root

    def staging_path(self, upload_id: str) -> Path:
        # upload_id is validated by the server before it ever gets here.
        return self._root / f"{upload_id}.part"

    # --- quota helpers (all called with self._lock held) ----------------

    def _reserve_locked(self, rec: _UploadRecord, amount: int) -> None:
        amount = max(0, int(amount))
        if amount <= 0:
            return
        quota = self.quota
        if quota is None or not quota.enabled:
            return
        quota.reserve(amount)
        rec.reserved += amount

    def _release_locked(self, rec: _UploadRecord) -> None:
        amount = rec.reserved
        rec.reserved = 0
        if amount:
            quota = self.quota
            if quota is not None and quota.enabled:
                quota.release(amount)

    def _unlink_part(self, upload_id: str) -> None:
        try:
            self.staging_path(upload_id).unlink()
        except FileNotFoundError:
            pass
        except OSError:
            # A slice's thread may still hold the file for a moment on
            # Windows: a leftover is pruned later.
            pass

    def _drop_locked(self, upload_id: str, rec: _UploadRecord) -> None:
        if self._active.get(upload_id) is rec:
            del self._active[upload_id]
        self._release_locked(rec)
        self._unlink_part(upload_id)

    # --- lifecycle ------------------------------------------------------

    def prune(self) -> None:
        cutoff = time.time() - STAGING_MAX_AGE
        now = time.monotonic()
        with self._lock:
            for upload_id in list(self._active):
                rec = self._active[upload_id]
                if rec.last_activity < cutoff:
                    self._drop_locked(upload_id, rec)
            for upload_id in list(self._completed):
                if now - self._completed[upload_id][2] > COMPLETED_TTL:
                    del self._completed[upload_id]
            active_names = {f"{uid}.part" for uid in self._active}
        # Orphan slices (e.g. left by an older server or a direct writer).
        for part in self._root.glob("*.part"):
            if part.name in active_names:
                continue
            try:
                if part.stat().st_mtime < cutoff:
                    part.unlink()
            except OSError:
                pass

    def begin(self, upload_id: str, owner: str, total: int,
              copies: int = 1) -> _UploadRecord:
        """Start (or restart) an upload and reserve its full quota cost."""
        total = max(0, int(total))
        copies = max(1, int(copies))
        with self.lock(upload_id):
            with self._lock:
                old = self._active.get(upload_id)
                if old is not None:
                    if old.owner != owner:
                        raise UploadAccessError()
                    self._drop_locked(upload_id, old)
                self._unlink_part(upload_id)
                rec = _UploadRecord(owner, total)
                try:
                    self._reserve_locked(rec, total * copies)
                except BaseException:
                    self._unlink_part(upload_id)
                    raise
                self._active[upload_id] = rec
                return rec

    def ensure_slice(self, upload_id: str, owner: str,
                     copies: int = 1) -> _UploadRecord | None:
        """Fetch the active upload and grow the quota hold if the phone
        selected more destination copies than at offset 0.

        A quota refusal drops the upload (reservation released, staging
        removed) and re-raises 507; another session's upload raises
        UploadAccessError.
        """
        copies = max(1, int(copies))
        with self.lock(upload_id):
            with self._lock:
                rec = self._active.get(upload_id)
                if rec is None:
                    return None
                if rec.owner != owner:
                    raise UploadAccessError()
                rec.last_activity = time.time()
                desired = rec.total * copies
                if desired > rec.reserved:
                    try:
                        self._reserve_locked(rec, desired - rec.reserved)
                    except BaseException:
                        self._drop_locked(upload_id, rec)
                        raise
                return rec

    def drop(self, upload_id: str, owner: str | None = None) -> None:
        """Remove an upload, releasing its reservation and staging file."""
        with self.lock(upload_id):
            with self._lock:
                rec = self._active.get(upload_id)
                if rec is not None:
                    if owner is not None and rec.owner != owner:
                        raise UploadAccessError()
                    self._drop_locked(upload_id, rec)
                elif owner is None:
                    self._unlink_part(upload_id)

    def cancel(self, upload_id: str, owner: str) -> None:
        """Cancel an upload; an unknown id is a harmless no-op."""
        with self.lock(upload_id):
            with self._lock:
                rec = self._active.get(upload_id)
                if rec is not None:
                    if rec.owner != owner:
                        raise UploadAccessError()
                    self._drop_locked(upload_id, rec)
                    return
                entry = self._completed.get(upload_id)
                if entry is not None:
                    if entry[0] != owner:
                        raise UploadAccessError()
                    return
                self._unlink_part(upload_id)

    def discard(self, upload_id: str) -> None:
        """Best-effort direct cleanup (also used by unit/direct writers)."""
        with self.lock(upload_id):
            with self._lock:
                rec = self._active.pop(upload_id, None)
                if rec is not None:
                    self._release_locked(rec)
                self._unlink_part(upload_id)

    # --- completion cache ----------------------------------------------

    def completed_result(self, upload_id: str, owner: str) -> dict | None:
        """Cached final result for a retried slice, or None."""
        now = time.monotonic()
        with self.lock(upload_id):
            with self._lock:
                entry = self._completed.get(upload_id)
                if entry is None:
                    return None
                eowner, result, ts = entry
                if now - ts > COMPLETED_TTL:
                    del self._completed[upload_id]
                    return None
                if eowner != owner:
                    raise UploadAccessError()
                return copy.deepcopy(result)

    def _remember_completed_locked(self, upload_id: str, owner: str,
                                   result: dict) -> None:
        now = time.monotonic()
        for uid in [uid for uid, (_o, _r, ts) in self._completed.items()
                    if now - ts > COMPLETED_TTL]:
            del self._completed[uid]
        while len(self._completed) >= COMPLETED_MAX:
            oldest = min(self._completed,
                         key=lambda uid: self._completed[uid][2])
            del self._completed[oldest]
        self._completed[upload_id] = (owner, copy.deepcopy(result), now)

    # --- copy / finalize -------------------------------------------------

    def _copy_to_dests(self, upload_id: str, safe_name: str,
                       dest_dirs: list[Path]) -> list[dict]:
        staging = self.staging_path(upload_id)
        if not staging.is_file():
            raise DiskError("Cannot read the uploaded file")
        written: list[dict] = []
        created: list[Path] = []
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
                        created.append(target)
                        with claim:
                            shutil.copyfileobj(src, claim, 1024 * 1024)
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
        except BaseException:
            # A send either lands in every selected folder or nowhere:
            # roll back the copies already claimed so a later failure
            # never leaves a half-delivered file behind.
            for target in reversed(created):
                try:
                    target.unlink()
                except OSError:
                    pass
            raise
        return written

    def finalize(self, upload_id: str, safe_name: str,
                 dest_dirs: list[Path]) -> list[dict]:
        """Copy the finished staging file into every selected folder.

        Each folder gets its own uniquified name (``report (2).pdf`` when
        ``report.pdf`` is already there), so two destinations can never
        overwrite anything. The staging file is removed even when one copy
        fails: the send is over either way.
        """
        with self.lock(upload_id):
            try:
                return self._copy_to_dests(upload_id, safe_name, dest_dirs)
            finally:
                self.discard(upload_id)

    def finish(self, upload_id: str, owner: str, safe_name: str,
               dest_dirs: list[Path], total: int, file_hash: str) -> dict:
        """Finalize an owned upload, cache and return the success JSON.

        On success the quota hold is released (the real destination files
        now count through the folder scan), staging is removed and the
        result is cached for idempotent final-slice retries. On any error
        the staging file is removed and the reservation released before
        the error propagates.
        """
        with self.lock(upload_id):
            with self._lock:
                rec = self._active.get(upload_id)
                if rec is None:
                    raise DiskError("Cannot read the uploaded file")
                if rec.owner != owner:
                    raise UploadAccessError()
            try:
                written = self._copy_to_dests(upload_id, safe_name, dest_dirs)
            except BaseException:
                with self._lock:
                    rec2 = self._active.get(upload_id)
                    if rec2 is not None:
                        self._drop_locked(upload_id, rec2)
                    else:
                        self._unlink_part(upload_id)
                raise
            result = {
                "success": True,
                "filename": (written[0]["name"] if len(written) == 1
                             else safe_name),
                "size": total,
                "sha256": file_hash,
                "destinations": written,
            }
            with self._lock:
                rec2 = self._active.get(upload_id)
                if rec2 is not None:
                    self._release_locked(rec2)
                    del self._active[upload_id]
                self._unlink_part(upload_id)
                self._remember_completed_locked(upload_id, owner, result)
            return copy.deepcopy(result)

    def cleanup(self) -> None:
        with self._lock:
            for rec in list(self._active.values()):
                self._release_locked(rec)
            self._active.clear()
            self._completed.clear()
            shutil.rmtree(self._root, ignore_errors=True)
