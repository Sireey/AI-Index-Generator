"""
Tests for Phase 5: Evidence Mapping (RAG + LLM validation)

Run with: python tests/test_phase_5.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from evidence_mapping import (  # noqa: E402
    ALLOWED_SECTION_TYPES,
    HashEmbeddingFunction,
    run_phase_5,
)


def dummy_llm(concept: str, passage: str) -> str:
    """
    Deterministic mock LLM: returns YES if the concept string appears in the passage.
    Ensures no network calls during tests while preserving binary output.
    """
    return "YES" if concept.lower() in passage.lower() else "NO"


def run_with_stubs(top_k: int = 3):
    """Helper to run Phase 5 with deterministic, local components."""
    return run_phase_5(
        top_k=top_k,
        embedding_function=HashEmbeddingFunction(),
        llm_checker=dummy_llm,
    )


def test_every_concept_appears_once():
    evidence = run_with_stubs()
    phase4 = json.loads(Path("outputs/phase_4_ontology.json").read_text(encoding="utf-8"))
    assert len(evidence) == len(phase4["ontology"]), "Each ontology concept must appear exactly once"

    ids = [e["concept_id"] for e in evidence]
    assert len(ids) == len(set(ids)), "Concept IDs must be unique"


def test_pages_exist_and_allowed_sections_only():
    evidence = run_with_stubs()

    phase1_pages = {p["page"] for p in json.loads(Path("outputs/phase_1_pages.json").read_text(encoding="utf-8"))["pages"]}
    page_sections = {}
    for page in json.loads(Path("outputs/phase_2_enriched.json").read_text(encoding="utf-8"))["pages"]:
        page_sections.setdefault(page["page"], set()).add(page["section_type"])

    for entry in evidence:
        for loc in entry["locations"]:
            assert loc["page"] in phase1_pages, f"Page {loc['page']} not found in Phase 1 output"
            section_types = page_sections.get(loc["page"], set())
            assert section_types & ALLOWED_SECTION_TYPES, f"No allowed section type for page {loc['page']}"


def test_no_duplicate_locations_per_concept():
    evidence = run_with_stubs()
    for entry in evidence:
        seen = set()
        for loc in entry["locations"]:
            key = (loc["unit"], loc["page"])
            assert key not in seen, f"Duplicate location {key} for concept {entry['concept_id']}"
            seen.add(key)


def test_llm_outputs_are_binary_yes_no():
    run_with_stubs()
    log_path = Path("logs/phase_5.log")
    assert log_path.exists(), "Log file must be created"

    for line in log_path.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry.get("event") != "llm_response":
            continue
        assert entry["response"] in {"YES", "NO"}, "LLM response must be normalized to YES or NO"


def test_deterministic_runs_produce_same_output():
    evidence_first = run_with_stubs()
    evidence_second = run_with_stubs()
    assert evidence_first == evidence_second, "Phase 5 results must be deterministic across runs"


if __name__ == "__main__":
    all_tests = [
        test_every_concept_appears_once,
        test_pages_exist_and_allowed_sections_only,
        test_no_duplicate_locations_per_concept,
        test_llm_outputs_are_binary_yes_no,
        test_deterministic_runs_produce_same_output,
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
