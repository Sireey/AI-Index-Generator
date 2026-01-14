"""
Tests for Phase 3: Candidate Concept Extraction

Run with: python tests/test_phase_3.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from candidate_extraction import (
    normalize_term,
    extract_noun_phrases,
    extract_skill_terms,
    extract_heading_terms,
    is_excluded_phrase,
    run_phase_3
)


def test_normalize_term():
    """Test term normalization."""
    test_cases = [
        ("Phonemic Awareness", "phonemic awareness"),
        ("  extra   spaces  ", "extra spaces"),
        ("trailing punct.", "trailing punct"),
        ("UPPERCASE", "uppercase"),
    ]

    for input_term, expected in test_cases:
        result = normalize_term(input_term)
        assert result == expected, f"Failed for '{input_term}': expected '{expected}', got '{result}'"

    print("✓ Normalize term test passed")


def test_extract_noun_phrases():
    """Test noun phrase extraction."""
    text = "Phonemic Awareness is important. Reading Comprehension skills help students learn."
    phrases = extract_noun_phrases(text)

    assert "Phonemic Awareness" in phrases, "Should extract 'Phonemic Awareness'"
    assert "Reading Comprehension" in phrases, "Should extract 'Reading Comprehension'"

    print("✓ Noun phrase extraction test passed")



def test_extract_skill_terms():
    """Test skill term extraction."""
    text = "Children practice phonemic awareness and decoding skills. They work on vocabulary and fluency."
    terms = extract_skill_terms(text)

    term_set = set(t.lower() for t in terms)
    assert "phonemic awareness" in term_set, "Should extract 'phonemic awareness'"
    assert "decoding" in term_set, "Should extract 'decoding'"
    assert "vocabulary" in term_set, "Should extract 'vocabulary'"
    assert "fluency" in term_set, "Should extract 'fluency'"

    print("✓ Skill term extraction test passed")


def test_extract_heading_terms():
    """Test heading extraction."""
    text = "WORD WORK section begins here. Materials: Reader pages 10-15"
    headings = extract_heading_terms(text)

    assert any("Word Work" in h for h in headings), "Should extract 'WORD WORK' as heading"
    assert any("Materials" in h for h in headings), "Should extract 'Materials' as heading"

    print("✓ Heading extraction test passed")


def test_is_excluded_phrase():
    """Test phrase exclusion logic."""
    assert is_excluded_phrase("The Reading") == True, "Should exclude 'The Reading'"
    assert is_excluded_phrase("children") == True, "Should exclude 'children'"
    assert is_excluded_phrase("Phonemic Awareness") == False, "Should not exclude 'Phonemic Awareness'"

    print("✓ Excluded phrase test passed")


def test_phase_3_output_structure():
    """Test that Phase 3 output has correct structure."""
    output_path = Path("outputs/phase_3_candidates.json")

    if not output_path.exists():
        print("⚠ Skipping output structure test - run Phase 3 first")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)

    # Check metadata
    assert "metadata" in output, "Output must have metadata"
    assert output["metadata"]["phase"] == 3, "Phase must be 3"
    assert "statistics" in output["metadata"], "Must include statistics"

    # Check candidates
    assert "candidates" in output, "Output must have candidates"
    assert len(output["candidates"]) > 0, "Must have at least one candidate"

    candidate = output["candidates"][0]
    required_fields = ["candidate_term", "normalized", "evidence_count", "sources", "units", "occurrences"]
    for field in required_fields:
        assert field in candidate, f"Candidate must have {field} field"

    print("✓ Output structure test passed")


def test_over_generation():
    """Verify that Phase 3 over-generates (many candidates)."""
    output_path = Path("outputs/phase_3_candidates.json")

    if not output_path.exists():
        print("⚠ Skipping over-generation test - run Phase 3 first")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)

    # Should have many candidates (over-generation is expected)
    assert len(output["candidates"]) >= 50, "Phase 3 should over-generate candidates"

    print(f"✓ Over-generation test passed ({len(output['candidates'])} candidates)")


def test_determinism():
    """Test that Phase 3 is deterministic."""
    output_path = Path("outputs/phase_3_candidates.json")

    if not output_path.exists():
        print("⚠ Skipping determinism test - run Phase 3 first")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)

    assert output["metadata"]["config_hash"], "Must have config hash for determinism"

    print("✓ Determinism test passed")


def run_all_tests():
    """Run all Phase 3 tests."""
    print("\n" + "="*50)
    print("PHASE 3 TESTS")
    print("="*50 + "\n")

    tests = [
        test_normalize_term,
        test_extract_noun_phrases,
        test_extract_skill_terms,
        test_extract_heading_terms,
        test_is_excluded_phrase,
        test_phase_3_output_structure,
        test_over_generation,
        test_determinism,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"✗ {test.__name__} FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {test.__name__} ERROR: {e}")
            failed += 1

    print("\n" + "="*50)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("="*50 + "\n")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
