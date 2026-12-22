import os
import re

DANGEROUS_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
DANGEROUS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def sanitize_filename(name: str) -> str:
    name = os.path.basename(name)
    name = DANGEROUS_CHARS.sub("_", name)
    name = name.strip(". ")
    if not name:
        name = "unnamed_file"
    stem, ext = os.path.splitext(name)
    # Windows ignores trailing dots/spaces when resolving a device name
    # ("CON .txt" still opens the console), so trim them before the
    # reserved-name check too.
    if stem.rstrip(" .").upper() in DANGEROUS_NAMES:
        stem = f"_{stem}"
    return stem + ext


def is_safe_path(base_dir: str, target: str) -> bool:
    """True only when `target` resolves inside `base_dir`.

    Compares path COMPONENTS (``commonpath``) instead of a string prefix:
    on Windows the comparison must be case-insensitive, and a plain
    ``startswith`` also let a sibling such as ``share-evil`` match
    ``share``. ``realpath`` first resolves ``..``, symlinks and
    junctions, so a link pointing outside the folder is refused too.
    Different drives (or an unusable path) answer False, never raise.
    """
    try:
        resolved = os.path.realpath(os.path.join(base_dir, target))
        base = os.path.realpath(base_dir)
        return os.path.normcase(os.path.commonpath([base, resolved])) == os.path.normcase(base)
    except (OSError, ValueError):
        return False
