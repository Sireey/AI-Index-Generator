"""
Tests for Phase 6B: Teacher-facing index expansion.

Run with: python tests/test_phase_6b_teacher_access.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from teacher_access_expansion import run_phase_6b  # noqa: E402


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_once():
    """Execute Phase 6B and return expanded index entries."""
    run_phase_6b()
    return load_json("outputs/final_index_expanded.json")["index"]


def test_aliases_have_no_locations_and_valid_see():
    index = run_once()
    canonical_terms = {e["term"] for e in index if e["type"] == "canonical"}
    canonical_ids = {e.get("term_id") for e in index if e["type"] == "canonical"}
    for entry in index:
        if entry["type"] == "alias":
            assert "locations" not in entry or not entry.get("locations"), "Alias must not carry page numbers"
            assert entry.get("see") in canonical_terms, "Alias must point to a canonical term"
        if entry["type"] == "compound":
            assert isinstance(entry.get("locations"), list), "Compound must include locations list (can be empty)"
            if entry.get("locations"):
                assert not entry.get("see"), "Compound with locations should not carry a See reference"
            else:
                assert entry.get("see") in canonical_terms, "Empty compound must reference a canonical term"


def test_canonical_count_matches_phase6a():
    expanded = run_once()
    canonical = [e for e in expanded if e["type"] == "canonical"]
    phase6a = load_json("outputs/final_index.json")["index"]
    assert len(canonical) == len(phase6a), "Canonical entries must match Phase 6A count"
    assert {c["term_id"] for c in canonical} == {c["term_id"] for c in phase6a}, "Canonical concepts must remain unchanged"


def test_deterministic_runs():
    first = run_once()
    second = run_once()
    assert first == second, "Expanded index must be deterministic across runs"


def test_aliases_increase_size():
    expanded = run_once()
    phase6a = load_json("outputs/final_index.json")["index"]
    assert len(expanded) > len(phase6a), "Expanded index should include aliases (more entries than Phase 6A)"


def test_compound_locations_subset_of_canonical():
    expanded = run_once()
    canonical_map = {}
    for c in expanded:
        if c["type"] != "canonical":
            continue
        canonical_map.setdefault(c["term"], set()).update(c.get("locations", []))
    for entry in expanded:
        if entry["type"] == "compound":
            base = entry.get("concept") or entry.get("see") or entry["term"]
            canonical_locations = canonical_map.get(base, set())
            assert set(entry.get("locations", [])) <= canonical_locations, "Compound locations must be subset of canonical evidence"


def test_compound_with_locations_has_no_see():
    expanded = run_once()
    for entry in expanded:
        if entry["type"] == "compound" and entry.get("locations"):
            assert not entry.get("see"), "Compound with locations must not carry See reference"


def test_compound_without_locations_is_cross_reference():
    expanded = run_once()
    for entry in expanded:
        if entry["type"] == "compound" and not entry.get("locations"):
            assert entry.get("see"), "Compound without locations must fall back to See reference"


if __name__ == "__main__":
    tests = [
        test_aliases_have_no_locations_and_valid_see,
        test_canonical_count_matches_phase6a,
        test_deterministic_runs,
        test_aliases_increase_size,
        test_compound_locations_subset_of_canonical,
    ]

    failed = 0
    for test in tests:
        try:
            test()
            print(f"[OK] {test.__name__} passed")
        except AssertionError as e:
            failed += 1
            print(f"[FAIL] {test.__name__} FAILED: {e}")

    sys.exit(0 if failed == 0 else 1)
