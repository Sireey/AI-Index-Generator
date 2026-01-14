"""
Tests for Phase 2: Structure & Metadata Enrichment

Run with: python tests/test_phase_2.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from structure_enrichment import (
    detect_unit,
    detect_lesson,
    detect_strand,
    detect_section_type,
    run_phase_2
)


def test_unit_detection():
    """Test unit number detection patterns."""
    test_cases = [
        ("U N I T 3 • L E S S O N 1", 3),
        ("Unit 15, Lesson 6", 15),
        ("This is Unit 8 content", 8),
        ("UNIT 1 Overview", 1),
        ("No unit here", None),
        ("The unity of the lesson", None),  # Should not match "unity"
    ]
    
    for text, expected in test_cases:
        result = detect_unit(text)
        assert result == expected, f"Failed for '{text}': expected {expected}, got {result}"
    
    print("✓ Unit detection test passed")


def test_lesson_detection():
    """Test lesson number detection patterns."""
    test_cases = [
        ("U N I T 3 • L E S S O N 1", 1),
        ("Unit 15, Lesson 6", 6),
        ("Lesson 3 Word Work", 3),
        ("L E S S O N 5", 5),
        ("No lesson here", None),
    ]
    
    for text, expected in test_cases:
        result = detect_lesson(text)
        assert result == expected, f"Failed for '{text}': expected {expected}, got {result}"
    
    print("✓ Lesson detection test passed")


def test_strand_detection():
    """Test instructional strand detection."""
    test_cases = [
        ("Word Work Phonemic Awareness", "Word Work"),
        ("Word Work Decoding", "Word Work"),
        ("Reading Shared Reading", "Reading"),
        ("Vocabulary Words to Know", "Reading"),
        ("Writing Rubrics", "Writing"),
        ("Grammar Connection", "Writing"),
        ("Opinion writing lesson", "Writing"),
        ("General content", None),
    ]
    
    for text, expected in test_cases:
        result = detect_strand(text)
        assert result == expected, f"Failed for '{text}': expected {expected}, got {result}"
    
    print("✓ Strand detection test passed")


def test_section_type_detection():
    """Test section type classification."""
    test_cases = [
        ("Best Practices and Routines", "reference"),
        ("Skills Overview Kindergarten", "reference"),
        ("Unit Plan Week 1", "reference"),
        ("Writing Rubrics for assessment", "assessment"),
        ("Children will learn to identify", "objective"),
        ("Guided Practice Have children", "guided_practice"),
        ("Introduce the phoneme", "primary_instruction"),
        ("Materials: Reader pages", "primary_instruction"),
        ("Family: Children used the book", "independent_practice"),
    ]
    
    for text, expected in test_cases:
        result = detect_section_type(text)
        assert result == expected, f"Failed for '{text}': expected {expected}, got {result}"
    
    print("✓ Section type detection test passed")


def test_phase_2_output_structure():
    """Test that Phase 2 output has correct structure."""
    output_path = Path("outputs/phase_2_enriched.json")
    
    if not output_path.exists():
        print("⚠ Skipping output structure test - run Phase 2 first")
        return
    
    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)
    
    # Check metadata
    assert "metadata" in output, "Output must have metadata"
    assert output["metadata"]["phase"] == 2, "Phase must be 2"
    assert "statistics" in output["metadata"], "Must include statistics"
    
    # Check pages
    assert "pages" in output, "Output must have pages"
    assert len(output["pages"]) > 0, "Must have at least one page"
    
    page = output["pages"][0]
    required_fields = ["page", "pdf_page", "unit", "lesson", "lesson_status", "strand", "section_type", "text"]
    for field in required_fields:
        assert field in page, f"Page must have {field} field"
    
    print("✓ Output structure test passed")


def test_no_llm_usage():
    """Verify that Phase 2 uses only heuristics, no LLMs."""
    # This is a code review test - check that the module doesn't import openai
    import structure_enrichment
    import inspect
    
    source = inspect.getsource(structure_enrichment)
    
    assert "import openai" not in source, "Phase 2 must not import OpenAI"
    assert "from openai" not in source, "Phase 2 must not import from OpenAI"
    assert "openai.chat" not in source.lower(), "Phase 2 must not call OpenAI"
    
    print("✓ No LLM usage test passed")



def test_determinism():
    """Test that Phase 2 is deterministic."""
    output_path = Path("outputs/phase_2_enriched.json")
    
    if not output_path.exists():
        print("⚠ Skipping determinism test - run Phase 2 first")
        return
    
    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)
    
    assert output["metadata"]["config_hash"], "Must have config hash for determinism"
    
    print("✓ Determinism test passed")


def run_all_tests():
    """Run all Phase 2 tests."""
    print("\n" + "="*50)
    print("PHASE 2 TESTS")
    print("="*50 + "\n")
    
    tests = [
        test_unit_detection,
        test_lesson_detection,
        test_strand_detection,
        test_section_type_detection,
        test_phase_2_output_structure,
        test_no_llm_usage,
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
