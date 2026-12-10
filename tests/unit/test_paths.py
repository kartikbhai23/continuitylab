"""Unit tests for path resolution."""
import pytest

from continuitylab.core.errors import ValidationError
from continuitylab.core.paths import get_path, path_matches_pattern, resolve_path

DOC = {
    "quests": {
        "q1": {"status": "completed", "tags": ["main", "early"]},
        "q2": {"status": "active"},
    },
    "inventory": {"items": {"scrap": {"count": 5}, "coil": {"count": 2}}},
    "abilities": {"unlocked": ["dash", "scan"]},
}


def test_concrete_path():
    assert resolve_path(DOC, "quests.q1.status") == [("quests.q1.status", "completed")]


def test_wildcard_over_map():
    results = resolve_path(DOC, "quests.*.status")
    assert sorted(results) == [("quests.q1.status", "completed"), ("quests.q2.status", "active")]


def test_wildcard_over_list():
    results = resolve_path(DOC, "abilities.unlocked.*")
    assert [v for _, v in results] == ["dash", "scan"]


def test_missing_path_empty():
    assert resolve_path(DOC, "quests.q9.status") == []
    assert resolve_path(DOC, "nope") == []


def test_index_path():
    assert resolve_path(DOC, "abilities.unlocked.1") == [("abilities.unlocked.1", "scan")]


def test_get_path_raises_on_missing():
    with pytest.raises(ValidationError):
        get_path(DOC, "quests.q9")


def test_get_path_rejects_wildcard():
    with pytest.raises(ValidationError):
        get_path(DOC, "quests.*")


def test_invalid_path():
    with pytest.raises(ValidationError):
        resolve_path(DOC, "a..b")
    with pytest.raises(ValidationError):
        resolve_path(DOC, "")


def test_path_matches_pattern():
    assert path_matches_pattern("inventory.items.scrap.count", "inventory.items.*.count")
    assert not path_matches_pattern("inventory.items.scrap.count", "inventory.*.count")
    assert path_matches_pattern("a.b", "a.*")