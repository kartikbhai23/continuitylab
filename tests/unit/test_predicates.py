"""Unit tests for the pattern matcher."""
from continuitylab.contracts.predicates import collect_bindings, match_pattern, validate_pattern_keys


def test_literal_match():
    result = match_pattern({"status": "completed"}, {"status": "completed", "stage": 1})
    assert result.matched
    assert result.bindings == [{}]


def test_literal_mismatch_reports_failure():
    result = match_pattern({"status": "completed"}, {"status": "active"})
    assert not result.matched
    assert result.failures


def test_value_capture():
    result = match_pattern({"status": "$s"}, {"status": "active"})
    assert result.matched
    assert result.bindings == [{"s": "active"}]


def test_key_capture():
    pattern = {"quests": {"$qid": {"status": "completed"}}}
    doc = {"quests": {"q1": {"status": "completed"}, "q2": {"status": "active"},
                      "q3": {"status": "completed"}}}
    bindings = collect_bindings(pattern, doc)
    assert sorted(b["qid"] for b in bindings) == ["q1", "q3"]


def test_consistent_capture_across_pattern():
    pattern = {"quests": {"$qid": {"status": "$s"}}, "log": {"$qid": {"last": "$s"}}}
    doc = {
        "quests": {"q1": {"status": "done"}},
        "log": {"q1": {"last": "done"}},
    }
    assert collect_bindings(pattern, doc) == [{"qid": "q1", "s": "done"}]
    doc_bad = {
        "quests": {"q1": {"status": "done"}},
        "log": {"q1": {"last": "other"}},
    }
    assert collect_bindings(pattern, doc_bad) == []


def test_fixed_bindings():
    pattern = {"quests": {"$qid": {"status": "completed"}}}
    doc = {"quests": {"q1": {"status": "active"}}}
    assert collect_bindings(pattern, doc, fixed={"qid": "q1"}) == []
    doc2 = {"quests": {"q1": {"status": "completed"}}}
    assert collect_bindings(pattern, doc2, fixed={"qid": "q1"}) == [{"qid": "q1"}]


def test_any_value():
    assert match_pattern({"x": "$any"}, {"x": 42}).matched
    assert match_pattern({"x": "$any"}, {"x": None}).matched


def test_any_key_existential():
    pattern = {"$any": {"status": "completed"}}
    assert match_pattern(pattern, {"a": {"status": "active"}, "b": {"status": "completed"}}).matched
    assert not match_pattern(pattern, {"a": {"status": "active"}}).matched


def test_list_elementwise():
    pattern = {"abilities": {"unlocked": ["dash", "$rest"]}}
    assert match_pattern(pattern, {"abilities": {"unlocked": ["dash", "scan"]}}).matched
    assert not match_pattern(pattern, {"abilities": {"unlocked": ["scan", "dash"]}}).matched


def test_numeric_canonical_equality():
    assert match_pattern({"n": 1}, {"n": 1.0}).matched


def test_mixed_key_capture_rejected_by_validation():
    pattern = {"$qid": {"status": "x"}, "type": "main"}
    problems = validate_pattern_keys(pattern)
    assert problems
    # and at match time it fails cleanly rather than crashing
    result = match_pattern(pattern, {"anything": {"status": "x"}})
    assert not result.matched


def test_missing_key_failure():
    result = match_pattern({"quests": {"q1": {}}}, {"quests": {"q2": {}}})
    assert not result.matched
    assert any("key missing" in f for f in result.failures)