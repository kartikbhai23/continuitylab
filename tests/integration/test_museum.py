"""Integration tests for the Save Museum: immutability, hashing, tamper
detection, safe imports and path traversal protection."""
import zipfile
from pathlib import Path

import pytest

from continuitylab.config import Project
from continuitylab.core.errors import (
    FixtureError,
    FixtureTamperedError,
    UnsafePathError,
    ValidationError,
)
from continuitylab.museum.database import Database
from continuitylab.museum.fixtures import FixtureStore, sha256_bytes, sha256_file
from continuitylab.museum.imports import resolve_inside, safe_extract_zip, validate_relative_path


@pytest.fixture()
def project(tmp_path: Path):
    p = Project.init(tmp_path / "proj", project_id="test-project", name="Test")
    p.ensure_dirs()
    db = Database(p.data_dir / "continuitylab.sqlite3")
    from continuitylab.core.models import LaunchSpec, VersionRef

    db.upsert_version({
        "version_id": "game-1.0",
        "game_id": "test-game",
        "label": "v1.0",
        "adapter": "mock",
        "launch": {"command": ["true"]},
        "metadata": {},
        "created_at": "2026-12-10",
    })
    db.close()
    p = Project(tmp_path / "proj")  # reload
    p.ensure_dirs()
    store = FixtureStore(p.museum_dir, Database(p.data_dir / "continuitylab.sqlite3"))
    return p, store


def make_save(tmp_path: Path, content: str = "SAVEv1") -> Path:
    src = tmp_path / "source_save.bin"
    src.write_bytes(content.encode())
    return src


def test_import_and_read(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    record = store.import_fixture(
        src,
        fixture_id="save-001",
        game_version_id="game-1.0",
        schema_version="1",
        description="early game save",
        tags=["quest", "inventory"],
    )
    assert record["sha256"] == sha256_bytes(b"SAVEv1")
    assert store.read_bytes("save-001") == b"SAVEv1"
    fetched = store.get("save-001")
    assert fetched["tags"] == ["quest", "inventory"]
    assert fetched["schema_version"] == "1"


def test_reimport_same_content_idempotent(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    r1 = store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")
    r2 = store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")
    assert r1["sha256"] == r2["sha256"]
    assert len(store.list()) == 1


def test_reimport_different_content_rejected(project, tmp_path):
    p, store = project
    src = make_save(tmp_path, "SAVEv1")
    store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")
    src2 = tmp_path / "other.bin"
    src2.write_bytes(b"SAVEv2-DIFFERENT")
    with pytest.raises(FixtureError, match="immutable"):
        store.import_fixture(src2, fixture_id="s", game_version_id="game-1.0")


def test_unknown_version_rejected(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    with pytest.raises(FixtureError, match="unknown game version"):
        store.import_fixture(src, fixture_id="s", game_version_id="nope")


def test_invalid_fixture_id_rejected(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    with pytest.raises(ValidationError):
        store.import_fixture(src, fixture_id="../escape", game_version_id="game-1.0")


def test_empty_file_rejected(project, tmp_path):
    p, store = project
    src = tmp_path / "empty.bin"
    src.write_bytes(b"")
    with pytest.raises(FixtureError, match="empty"):
        store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")


def test_tamper_detection(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")
    fixture_path = store.fixture_path(store.get("s"))
    # simulate tampering (file is read-only; force writable)
    fixture_path.chmod(0o644)
    fixture_path.write_bytes(b"TAMPERED")
    with pytest.raises(FixtureTamperedError):
        store.read_bytes("s")


def test_copy_to_session_does_not_touch_museum(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    record = store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")
    before = sha256_file(store.fixture_path(record))
    dest = tmp_path / "session"
    store.copy_to("s", dest)
    assert (dest / "s.bin").read_bytes() == b"SAVEv1"
    assert sha256_file(store.fixture_path(record)) == before


def test_validation_status_update(project, tmp_path):
    p, store = project
    src = make_save(tmp_path)
    store.import_fixture(src, fixture_id="s", game_version_id="game-1.0")
    store.set_validation("s", "valid", "loads in game-1.0")
    assert store.get("s")["validation_status"] == "valid"


# -- safe imports ---------------------------------------------------------------


def test_validate_relative_path_rejects_traversal():
    assert validate_relative_path("a/b/c.txt") == "a/b/c.txt"
    for bad in ["../etc/passwd", "a/../../b", "/absolute/path", "C:\\windows", "a//..", "\x00bad"]:
        with pytest.raises(UnsafePathError):
            validate_relative_path(bad)


def test_resolve_inside_rejects_escape(tmp_path):
    base = tmp_path / "data"
    base.mkdir()
    assert resolve_inside(base, "x/y.txt") == (base / "x" / "y.txt").resolve()
    with pytest.raises(UnsafePathError):
        resolve_inside(base, "../outside")


def test_safe_extract_zip_rejects_zip_slip(tmp_path):
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../../evil.txt", "pwned")
    dest = tmp_path / "dest"
    with pytest.raises(UnsafePathError):
        safe_extract_zip(archive, dest)
    assert not (tmp_path.parent / "evil.txt").exists()


def test_safe_extract_zip_rejects_absolute_member(tmp_path):
    archive = tmp_path / "abs.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("/tmp/evil.txt", "pwned")
    with pytest.raises(UnsafePathError):
        safe_extract_zip(archive, tmp_path / "dest")


def test_safe_extract_zip_normal_archive(tmp_path):
    archive = tmp_path / "good.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("a.txt", "hello")
        zf.writestr("sub/b.txt", "world")
    dest = tmp_path / "dest"
    extracted = safe_extract_zip(archive, dest)
    assert len(extracted) == 2
    assert (dest / "a.txt").read_text() == "hello"
    assert (dest / "sub" / "b.txt").read_text() == "world"


def test_safe_extract_zip_rejects_oversized_member(tmp_path):
    archive = tmp_path / "big.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("big.txt", "x" * 10_000)
    with pytest.raises(UnsafePathError):
        safe_extract_zip(archive, tmp_path / "dest", max_member_bytes=1000)