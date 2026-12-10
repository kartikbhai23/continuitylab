"""Unit tests for canonicalisation."""
import pytest

from continuitylab.core.canonical import canonical_json, canonicalize, state_hash


def test_key_order_does_not_matter():
    a = {"b": 1, "a": {"y": 2, "x": 1}}
    b = {"a": {"x": 1, "y": 2}, "b": 1}
    assert canonicalize(a) == canonicalize(b)
    assert state_hash(a) == state_hash(b)


def test_list_order_is_significant_by_default():
    a = {"items": [1, 2, 3]}
    b = {"items": [3, 2, 1]}
    assert state_hash(a) != state_hash(b)


def test_set_paths_make_lists_order_independent():
    obs = {"abilities": {"unlocked": ["dash", "scan", "override"]}}
    obs2 = {"abilities": {"unlocked": ["override", "dash", "scan"]}}
    assert state_hash(obs) != state_hash(obs2)
    assert state_hash(obs, set_paths=["abilities.unlocked"]) == state_hash(
        obs2, set_paths=["abilities.unlocked"]
    )


def test_set_path_wildcards():
    obs = {"quests": {"q1": {"tags": ["b", "a"]}, "q2": {"tags": ["z"]}}}
    obs2 = {"quests": {"q1": {"tags": ["a", "b"]}, "q2": {"tags": ["z"]}}}
    assert state_hash(obs, set_paths=["quests.*.tags"]) == state_hash(obs2, set_paths=["quests.*.tags"])


def test_float_normalisation():
    a = {"energy": {"current": 40.0}}
    b = {"energy": {"current": 40}}
    assert canonicalize(a) == canonicalize(b)
    c = {"energy": {"current": 40.0000000000001}}
    assert canonicalize(a) == canonicalize(c)  # within precision
    d = {"energy": {"current": 40.5}}
    assert canonicalize(a) != canonicalize(d)


def test_non_finite_rejected():
    with pytest.raises(ValueError):
        canonicalize({"x": float("nan")})
    with pytest.raises(ValueError):
        canonicalize({"x": float("inf")})


def test_unsupported_type_rejected():
    with pytest.raises(TypeError):
        canonicalize({"x": {1, 2}})  # sets are not JSON


def test_canonical_json_deterministic():
    a = {"z": 1, "a": [3, 2, 1]}
    assert canonical_json(canonicalize(a)) == '{"a":[3,2,1],"z":1}'


def test_state_hash_stable_across_calls():
    obs = {"quests": {"q": {"status": "completed"}}, "n": 3}
    assert state_hash(obs) == state_hash(obs)
    assert len(state_hash(obs)) == 64