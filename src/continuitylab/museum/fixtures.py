"""Immutable save-fixture store (the Save Museum).

Fixtures are write-once, read-only, content-addressed files:

* ``museum/fixtures/<fixture_id>/<sha256>.bin``
* re-importing the same content under the same id is idempotent;
* different content under an existing id is rejected (fixtures are evidence);
* every read verifies the SHA-256 and raises :class:`FixtureTamperedError`
  on mismatch;
* runs copy fixtures into temporary session directories — the museum is
  never written to during a run (ADR-0005).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
from pathlib import Path
from typing import Any, Callable

from ..core.errors import FixtureError, FixtureTamperedError, ValidationError
from ..core.models import utc_now_iso
from .database import Database

MAX_FIXTURE_BYTES = 256 * 1024 * 1024  # 256 MiB sanity cap
_CHUNK = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(_CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FixtureStore:
    def __init__(
        self,
        museum_dir: Path,
        db: Database,
        version_exists: Callable[[str], bool] | None = None,
    ) -> None:
        self.museum_dir = Path(museum_dir)
        self.fixtures_dir = self.museum_dir / "fixtures"
        self.fixtures_dir.mkdir(parents=True, exist_ok=True)
        self.db = db
        self._version_exists = version_exists or (
            lambda vid: db.get_version(vid) is not None
        )

    # -- import ---------------------------------------------------------------

    def import_fixture(
        self,
        source: Path,
        *,
        fixture_id: str,
        game_version_id: str,
        schema_version: str = "",
        description: str = "",
        tags: list[str] | None = None,
        provenance: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Import a save file into the museum (write-once)."""
        source = Path(source)
        if not source.is_file():
            raise FixtureError(f"source save file not found: {source}")
        size = source.stat().st_size
        if size == 0:
            raise FixtureError("refusing to import an empty save file")
        if size > MAX_FIXTURE_BYTES:
            raise FixtureError(f"save file exceeds {MAX_FIXTURE_BYTES} byte limit")
        _validate_fixture_id(fixture_id)
        if not self._version_exists(game_version_id):
            raise FixtureError(f"unknown game version: {game_version_id}")

        digest = sha256_file(source)
        existing = self.db.get_fixture(fixture_id)
        if existing is not None:
            if existing["sha256"] == digest:
                return existing  # idempotent re-import
            raise FixtureError(
                f"fixture id {fixture_id!r} already exists with different content "
                f"(stored {existing['sha256'][:12]}…, imported {digest[:12]}…). "
                "Fixtures are immutable evidence; use a new fixture id."
            )

        target_dir = self.fixtures_dir / fixture_id
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{digest}.bin"
        if not target.exists():
            tmp = target.with_suffix(".tmp")
            shutil.copyfile(source, tmp)
            # verify the copy before making it permanent
            if sha256_file(tmp) != digest:
                tmp.unlink(missing_ok=True)
                raise FixtureError("copy verification failed during import")
            os.replace(tmp, target)
        _make_readonly(target)

        record = {
            "fixture_id": fixture_id,
            "game_version_id": game_version_id,
            "schema_version": schema_version,
            "description": description,
            "tags": tags or [],
            "provenance": provenance or {},
            "created_at": utc_now_iso(),
            "sha256": digest,
            "file_path": str(target.relative_to(self.museum_dir)),
            "size_bytes": size,
            "validation_status": "unvalidated",
        }
        self.db.insert_fixture(record)
        return record

    # -- access ---------------------------------------------------------------

    def get(self, fixture_id: str) -> dict[str, Any] | None:
        return self.db.get_fixture(fixture_id)

    def list(self) -> list[dict[str, Any]]:
        return self.db.list_fixtures()

    def fixture_path(self, record: dict[str, Any]) -> Path:
        return self.museum_dir / record["file_path"]

    def read_bytes(self, fixture_id: str) -> bytes:
        """Read fixture bytes with hash verification (tamper detection)."""
        record = self.db.get_fixture(fixture_id)
        if record is None:
            raise FixtureError(f"unknown fixture: {fixture_id}")
        path = self.fixture_path(record)
        if not path.is_file():
            raise FixtureError(f"fixture file missing for {fixture_id}: {path}")
        actual = sha256_file(path)
        if actual != record["sha256"]:
            raise FixtureTamperedError(
                f"fixture {fixture_id} hash mismatch: stored {record['sha256'][:12]}…, "
                f"on disk {actual[:12]}…",
                details={"fixture_id": fixture_id},
            )
        with open(path, "rb") as fh:
            return fh.read()

    def copy_to(self, fixture_id: str, dest_dir: Path, dest_name: str | None = None) -> Path:
        """Copy a verified fixture into a session directory (never in place)."""
        data = self.read_bytes(fixture_id)
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        target = dest_dir / (dest_name or f"{fixture_id}.bin")
        with open(target, "wb") as fh:
            fh.write(data)
        return target

    def set_validation(self, fixture_id: str, status: str, message: str = "") -> None:
        if self.db.get_fixture(fixture_id) is None:
            raise FixtureError(f"unknown fixture: {fixture_id}")
        self.db.set_fixture_validation(fixture_id, status, message)

    def history(self, fixture_id: str) -> list[dict[str, Any]]:
        return self.db.history_for_fixture(fixture_id)


def _validate_fixture_id(fixture_id: str) -> None:
    import re

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", fixture_id):
        raise ValidationError(
            f"invalid fixture id {fixture_id!r}: use letters, digits, '.', '_' or '-' "
            "(max 64 chars)"
        )


def _make_readonly(path: Path) -> None:
    try:
        path.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    except OSError:
        pass  # best effort on filesystems without permission support