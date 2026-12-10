"""Safe handling of untrusted imported data.

Imported fixtures, scenario files and reproduction bundles are untrusted. This
module enforces:

* relative-path validation (no absolute paths, no ``..``, no drive letters,
  no null bytes, no symlink escapes);
* zip extraction with zip-slip protection and per-member/total size caps;
* rejection of symlink/hardlink members and excessive member counts.

No imported data is ever executed.
"""
from __future__ import annotations

import zipfile
from pathlib import Path, PurePosixPath

from ..core.errors import UnsafePathError

MAX_ZIP_MEMBERS = 10_000
MAX_TOTAL_BYTES = 512 * 1024 * 1024  # 512 MiB
MAX_MEMBER_BYTES = 64 * 1024 * 1024  # 64 MiB


def validate_relative_path(raw: str, *, what: str = "path") -> str:
    """Validate a path that will be used inside the project data area.

    Returns the normalised relative path string. Raises UnsafePathError for
    absolute paths, parent traversal, null bytes and other unsafe forms.
    """
    if not isinstance(raw, str) or not raw.strip():
        raise UnsafePathError(f"empty {what}")
    if "\x00" in raw:
        raise UnsafePathError(f"null byte in {what}: {raw!r}")
    candidate = PurePosixPath(raw.replace("\\", "/"))
    if candidate.is_absolute() or (len(raw) > 1 and raw[1] == ":"):
        raise UnsafePathError(f"absolute path not allowed in {what}: {raw!r}")
    parts: list[str] = []
    for part in candidate.parts:
        if part == "..":
            raise UnsafePathError(f"path traversal not allowed in {what}: {raw!r}")
        if part in (".", "/"):
            continue
        parts.append(part)
    if not parts:
        raise UnsafePathError(f"path resolves to nothing: {raw!r}")
    return "/".join(parts)


def resolve_inside(base: Path, relative: str) -> Path:
    """Resolve ``relative`` inside ``base`` after validation, rejecting escapes.

    The base must exist or be creatable; the resolved path must remain inside
    the base even after resolving symlinks of existing components.
    """
    rel = validate_relative_path(relative)
    base = Path(base).resolve()
    target = (base / rel).resolve()
    if target != base and base not in target.parents:
        raise UnsafePathError(f"path escapes data directory: {relative!r}")
    return target


def safe_extract_zip(
    archive: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_ZIP_MEMBERS,
    max_total_bytes: int = MAX_TOTAL_BYTES,
    max_member_bytes: int = MAX_MEMBER_BYTES,
) -> list[Path]:
    """Extract a zip archive safely into ``dest_dir``.

    Rejects: absolute member paths, ``..`` traversal, symlink/hardlink
    members, more than ``max_members`` entries, members larger than
    ``max_member_bytes`` and a total uncompressed size above
    ``max_total_bytes``. Returns the list of extracted file paths.
    """
    archive = Path(archive)
    if not archive.is_file():
        raise UnsafePathError(f"archive not found: {archive}")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_root = dest_dir.resolve()

    extracted: list[Path] = []
    total = 0
    with zipfile.ZipFile(archive) as zf:
        infos = zf.infolist()
        if len(infos) > max_members:
            raise UnsafePathError(
                f"archive contains {len(infos)} members (limit {max_members})"
            )
        for info in infos:
            name = info.filename
            # zip-slip: reject absolute paths and traversal
            if name.startswith(("/", "\\")) or "\x00" in name:
                raise UnsafePathError(f"unsafe member path in archive: {name!r}")
            pure = PurePosixPath(name.replace("\\", "/"))
            if pure.is_absolute() or ".." in pure.parts:
                raise UnsafePathError(f"unsafe member path in archive: {name!r}")
            # reject links and special files (type bits, when present, must be
            # regular file or directory; entries with no type bits — common for
            # zips written on Windows or by libraries — are accepted as files).
            # Literal POSIX type bits: Python 3.14 turned stat.S_IFMT into a
            # function, so literals keep this compatible with 3.11–3.14.
            _S_IFMT = 0o170000
            _S_IFREG = 0o100000
            _S_IFDIR = 0o040000
            mode = info.external_attr >> 16
            file_type = mode & _S_IFMT
            if file_type != 0 and file_type not in (_S_IFREG, _S_IFDIR):
                raise UnsafePathError(f"unsafe member type in archive: {name!r}")
            if info.file_size > max_member_bytes:
                raise UnsafePathError(
                    f"archive member too large: {name!r} ({info.file_size} bytes)"
                )
            total += info.file_size
            if total > max_total_bytes:
                raise UnsafePathError("archive total uncompressed size exceeds limit")
            target = (dest_root / pure).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise UnsafePathError(f"member escapes destination: {name!r}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as dst:
                _copy_bounded(src, dst, max_member_bytes, name)
            extracted.append(target)
    return extracted


def _copy_bounded(src, dst, limit: int, name: str) -> None:
    written = 0
    while True:
        chunk = src.read(65536)
        if not chunk:
            break
        written += len(chunk)
        if written > limit:
            raise UnsafePathError(f"archive member exceeded size limit while reading: {name!r}")
        dst.write(chunk)