"""
Tests for Phase 6: Index Assembly

Run with: python tests/test_phase_6_index.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from index_assembly import run_phase_6_index  # noqa: E402


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def run_once():
    """Run index assembly and return index entries."""
    run_phase_6_index()
    return load_json("outputs/final_index.json")["index"]


def test_entries_have_locations_and_no_duplicates():
    index = run_once()
    for entry in index:
        assert entry["locations"], f"Entry {entry['term_id']} must have at least one location"
        seen = set()
        for loc in entry["locations"]:
            key = (loc["unit"], loc["page"])
            assert key not in seen, f"Duplicate location {key} for term {entry['term_id']}"
            seen.add(key)


def test_alphabetical_ordering():
    index = run_once()
    terms = [entry["term"] for entry in index]
    sorted_terms = sorted(terms, key=lambda t: t.lower())
    assert terms == sorted_terms, "Index entries must be alphabetically ordered by term"


def test_deterministic_runs():
    first = run_once()
    second = run_once()
    assert first == second, "Index assembly must be deterministic across runs"


def test_only_terms_with_evidence_included():
    index = run_once()
    evidence = load_json("outputs/phase_5_evidence.json")["evidence"]
    evidence_ids_with_locations = {
        e["concept_id"] for e in evidence if e.get("locations")
    }
    index_ids = {entry["term_id"] for entry in index}
    assert index_ids <= evidence_ids_with_locations, "Index must only include concepts with evidence"


if __name__ == "__main__":
    all_tests = [
        test_entries_have_locations_and_no_duplicates,
        test_alphabetical_ordering,
        test_deterministic_runs,
        test_only_terms_with_evidence_included,
    ]

    failed = 0
    for test in all_tests:
        try:
            test()
            print(f"[OK] {test.__name__} passed")
        except AssertionError as e:
            failed += 1
            print(f"[FAIL] {test.__name__} FAILED: {e}")

    sys.exit(0 if failed == 0 else 1)
