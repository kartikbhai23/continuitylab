"""Unit tests for observation comparison and first divergence."""
from continuitylab.core.comparison import diff_observations, find_first_divergence


BASE = {"quests": {"q1": {"status": "completed"}}, "energy": {"current": 40}}
CAND_SAME = {"energy": {"current": 40}, "quests": {"q1": {"status": "completed"}}}
CAND_DIFF = {"quests": {"q1": {"status": "active"}}, "energy": {"current": 40}}


def test_identical_observations():
    result = diff_observations(BASE, CAND_SAME)
    assert result.identical
    assert result.changes == []


def test_changed_node_detected():
    result = diff_observations(BASE, CAND_DIFF)
    assert not result.identical
    changes = {n.path: n for n in result.changes}
    assert "quests.q1.status" in changes
    node = changes["quests.q1.status"]
    assert node.kind == "changed"
    assert node.baseline_value == "completed"
    assert node.candidate_value == "active"


def test_added_removed_nodes():
    b = {"a": 1, "b": 2}
    c = {"a": 1, "c": 3}
    result = diff_observations(b, c)
    kinds = {n.path: n.kind for n in result.changes}
    assert kinds == {"b": "removed", "c": "added"}


def test_summary_readable():
    result = diff_observations(BASE, CAND_DIFF)
    text = result.summary()
    assert "quests.q1.status" in text
    assert "completed" in text and "active" in text


def test_first_divergence_by_hash():
    steps = [
        {"index": 0, "action_id": "a", "baseline_state_hash": "h1", "candidate_state_hash": "h1"},
        {"index": 1, "action_id": "b", "baseline_state_hash": "h2", "candidate_state_hash": "h3"},
        {"index": 2, "action_id": "c", "baseline_state_hash": "h4", "candidate_state_hash": "h5"},
    ]
    div = find_first_divergence(steps)
    assert div is not None
    assert div.step_index == 1
    assert div.reason == "state_hash"


def test_first_divergence_by_contract():
    steps = [
        {"index": 0, "action_id": "a", "baseline_state_hash": "h1", "candidate_state_hash": "h1"},
        {"index": 1, "action_id": "b", "baseline_state_hash": "h2", "candidate_state_hash": "h2"},
    ]
    div = find_first_divergence(steps, contract_fired_at={1: "rule X violated"})
    assert div is not None
    assert div.step_index == 1
    assert div.reason == "contract"


def test_first_divergence_execution_error():
    steps = [
        {"index": 0, "action_id": "a", "baseline_state_hash": "h1", "candidate_state_hash": "h1",
         "candidate_error": "action failed"},
    ]
    div = find_first_divergence(steps)
    assert div is not None
    assert div.reason == "execution_error"


def test_identical_failure_on_both_sides_is_not_divergence():
    steps = [
        {"index": 0, "action_id": "a", "baseline_state_hash": "", "candidate_state_hash": "",
         "baseline_error": "needs a coil", "candidate_error": "needs a coil"},
        {"index": 1, "action_id": "b", "baseline_state_hash": "h2", "candidate_state_hash": "h2"},
    ]
    div = find_first_divergence(steps)
    assert div is None  # consistent failure, then consistent success


def test_different_failure_messages_diverge():
    steps = [
        {"index": 0, "action_id": "a", "baseline_state_hash": "", "candidate_state_hash": "",
         "baseline_error": "needs a coil", "candidate_error": "quest not active"},
    ]
    div = find_first_divergence(steps)
    assert div is not None
    assert div.reason == "execution_error"


def test_no_divergence():
    steps = [
        {"index": 0, "action_id": "a", "baseline_state_hash": "h1", "candidate_state_hash": "h1"},
    ]
    assert find_first_divergence(steps) is None