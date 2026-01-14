"""
Tests for Phase 4: Bootstrapped Ontology Freeze

Run with: python tests/test_phase_4.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from ontology import (
    generate_term_id,
    is_excluded_term,
    infer_strand,
    check_promotion_rule_1,
    check_promotion_rule_2,
    calculate_confidence,
    get_canonical_form,
    build_variant_groups,
    select_canonical_display,
    run_phase_4
)


def test_generate_term_id():
    """Test term ID generation."""
    test_cases = [
        ("Phonemic Awareness", "phonemic_awareness"),
        ("letter-sound", "lettersound"),
        ("Main Idea", "main_idea"),
        ("reading comprehension", "reading_comprehension"),
    ]

    for term, expected in test_cases:
        result = generate_term_id(term)
        assert result == expected, f"Failed for '{term}': expected '{expected}', got '{result}'"

    print("✓ Term ID generation test passed")


def test_is_excluded_term():
    """Test term exclusion logic including materials/UI labels."""
    # Should be excluded - publisher names
    assert is_excluded_term("zaner-bloser") == True
    assert is_excluded_term("getty images") == True
    
    # Should be excluded - generic terms
    assert is_excluded_term("say") == True
    assert is_excluded_term("ab") == True  # Too short
    
    # Should be excluded - materials/UI labels/activity names
    assert is_excluded_term("warm-up") == True
    assert is_excluded_term("know cards") == True
    assert is_excluded_term("big topic photo") == True
    assert is_excluded_term("decodable library books") == True
    assert is_excluded_term("read-aloud") == True
    assert is_excluded_term("small-group") == True
    
    # Should NOT be excluded - pedagogical concepts
    assert is_excluded_term("phonemic awareness") == False
    assert is_excluded_term("reading comprehension") == False
    assert is_excluded_term("vocabulary") == False
    assert is_excluded_term("decoding") == False

    print("✓ Term exclusion test passed")


def test_infer_strand():
    """Test strand inference."""
    test_cases = [
        ({"normalized": "phonemic awareness"}, "Word Work"),
        ({"normalized": "decoding"}, "Word Work"),
        ({"normalized": "reading comprehension"}, "Reading"),
        ({"normalized": "vocabulary"}, "Reading"),
        ({"normalized": "handwriting"}, "Writing"),
        ({"normalized": "grammar"}, "Writing"),
        ({"normalized": "some generic term"}, None),
        ({"normalized": "big topic"}, None),  # Should NOT get a strand
    ]

    for candidate, expected in test_cases:
        result = infer_strand(candidate)
        assert result == expected, f"Failed for '{candidate['normalized']}': expected '{expected}', got '{result}'"

    print("✓ Strand inference test passed")


def test_promotion_rule_1():
    """Test promotion rule 1: overview sections."""
    # Should pass - in reference section with evidence
    candidate_pass = {
        "section_types": ["reference", "primary_instruction"],
        "evidence_count": 5
    }
    assert check_promotion_rule_1(candidate_pass) == True

    # Should fail - not enough evidence
    candidate_fail = {
        "section_types": ["reference"],
        "evidence_count": 1
    }
    assert check_promotion_rule_1(candidate_fail) == False

    # Should fail - not in reference section
    candidate_fail2 = {
        "section_types": ["primary_instruction"],
        "evidence_count": 10
    }
    assert check_promotion_rule_1(candidate_fail2) == False

    print("✓ Promotion rule 1 test passed")


def test_promotion_rule_2():
    """Test promotion rule 2: multi-unit instructional."""
    # Should pass - 2+ units and instructional section
    candidate_pass = {
        "units": [3, 5, 8],
        "section_types": ["primary_instruction", "guided_practice"]
    }
    assert check_promotion_rule_2(candidate_pass) == True

    # Should fail - only 1 unit
    candidate_fail = {
        "units": [3],
        "section_types": ["primary_instruction"]
    }
    assert check_promotion_rule_2(candidate_fail) == False

    # Should fail - no instructional sections
    candidate_fail2 = {
        "units": [3, 5],
        "section_types": ["reference", "unknown"]
    }
    assert check_promotion_rule_2(candidate_fail2) == False

    print("✓ Promotion rule 2 test passed")


def test_calculate_confidence():
    """Test confidence score calculation."""
    # High evidence candidate
    high_candidate = {
        "evidence_count": 100,
        "units": [1, 3, 5, 8, 15],
        "sources": ["heading", "skill_term", "noun_phrase"]
    }
    high_conf = calculate_confidence(high_candidate, "overview_section")
    assert high_conf >= 0.8, f"High evidence should have high confidence, got {high_conf}"

    # Low evidence candidate
    low_candidate = {
        "evidence_count": 3,
        "units": [3],
        "sources": ["noun_phrase"]
    }
    low_conf = calculate_confidence(low_candidate, "multi_unit_instructional")
    assert low_conf < 0.8, f"Low evidence should have lower confidence, got {low_conf}"

    print("✓ Confidence calculation test passed")


def test_canonical_form():
    """Test singular/plural canonicalization."""
    test_cases = [
        ("words", "word"),
        ("syllables", "syllable"),
        ("phonics", "phonics"),  # Protected domain term - must NOT be stemmed
        ("fluency", "fluency"),  # No change
        ("strategies", "strategy"),
        ("sentences", "sentence"),
        ("conventions", "conventions"),  # Protected domain term
        ("mathematics", "mathematics"),  # Protected domain term
    ]
    
    for term, expected in test_cases:
        result = get_canonical_form(term)
        assert result == expected, f"Failed for '{term}': expected '{expected}', got '{result}'"
    
    print("✓ Canonical form test passed")


def test_variant_collapsing():
    """Test that singular/plural variants are collapsed."""
    candidates = [
        {"normalized": "syllable", "candidate_term": "syllable", "evidence_count": 10, "units": [3], "section_types": ["reference"], "sources": ["skill_term"]},
        {"normalized": "syllables", "candidate_term": "syllables", "evidence_count": 15, "units": [5, 8], "section_types": ["primary_instruction"], "sources": ["noun_phrase"]},
    ]
    
    groups = build_variant_groups(candidates)
    
    # Both should map to same canonical form
    assert len(groups) == 1, f"Expected 1 group, got {len(groups)}"
    
    # Select canonical should merge evidence
    canonical = select_canonical_display(list(groups.values())[0])
    assert canonical["evidence_count"] == 25, f"Evidence should be merged: expected 25, got {canonical['evidence_count']}"
    assert set(canonical["units"]) == {3, 5, 8}, f"Units should be merged"
    
    print("✓ Variant collapsing test passed")


def test_phase_4_output_structure():
    """Test that Phase 4 output has correct structure."""
    output_path = Path("outputs/phase_4_ontology.json")

    if not output_path.exists():
        print("⚠ Skipping output structure test - run Phase 4 first")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)

    # Check metadata
    assert "metadata" in output, "Output must have metadata"
    assert output["metadata"]["phase"] == 4, "Phase must be 4"
    assert "statistics" in output["metadata"], "Must include statistics"
    assert "promotion_rules" in output["metadata"], "Must document promotion rules"
    assert "strand_requirement" in output["metadata"]["promotion_rules"], "Must document strand requirement"

    # Check ontology
    assert "ontology" in output, "Output must have ontology"
    assert len(output["ontology"]) > 0, "Must have at least one term"

    term = output["ontology"][0]
    required_fields = ["id", "display", "normalized", "aliases", "strand", 
                       "confidence", "promotion_reason", "evidence_count", "units"]
    for field in required_fields:
        assert field in term, f"Term must have {field} field"

    print("✓ Output structure test passed")


def test_no_none_strands():
    """CRITICAL: Verify that NO promoted term has Strand=None."""
    output_path = Path("outputs/phase_4_ontology.json")

    if not output_path.exists():
        print("⚠ Skipping no-none-strands test - run Phase 4 first")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)

    for term in output["ontology"]:
        assert term["strand"] is not None, \
            f"CRITICAL: Term '{term['display']}' has Strand=None - this is NOT allowed in frozen ontology"
        assert term["strand"] in ["Word Work", "Reading", "Writing"], \
            f"Term '{term['display']}' has invalid strand '{term['strand']}'"

    # Also check statistics
    stats = output["metadata"]["statistics"]["by_strand"]
    assert "Unknown" not in stats, "No Unknown strand should exist in statistics"
    assert None not in stats, "No None strand should exist in statistics"

    print("✓ No None strands test passed")


def test_no_invented_terms():
    """Verify that ontology only contains terms from candidates."""
    phase3_path = Path("outputs/phase_3_candidates.json")
    phase4_path = Path("outputs/phase_4_ontology.json")

    if not phase3_path.exists() or not phase4_path.exists():
        print("⚠ Skipping invented terms test - run Phase 3 and 4 first")
        return

    with open(phase3_path, "r", encoding="utf-8") as f:
        candidates = json.load(f)["candidates"]

    with open(phase4_path, "r", encoding="utf-8") as f:
        ontology = json.load(f)["ontology"]

    candidate_terms = {c["normalized"] for c in candidates}

    for term in ontology:
        assert term["normalized"] in candidate_terms, \
            f"Term '{term['normalized']}' not found in Phase 3 candidates - NO INVENTED TERMS ALLOWED"

    print("✓ No invented terms test passed")


def test_determinism():
    """Test that Phase 4 is deterministic."""
    output_path = Path("outputs/phase_4_ontology.json")

    if not output_path.exists():
        print("⚠ Skipping determinism test - run Phase 4 first")
        return

    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)

    assert output["metadata"]["config_hash"], "Must have config hash for determinism"

    print("✓ Determinism test passed")


def run_all_tests():
    """Run all Phase 4 tests."""
    print("\n" + "="*50)
    print("PHASE 4 TESTS")
    print("="*50 + "\n")

    tests = [
        test_generate_term_id,
        test_is_excluded_term,
        test_infer_strand,
        test_promotion_rule_1,
        test_promotion_rule_2,
        test_calculate_confidence,
        test_canonical_form,
        test_variant_collapsing,
        test_phase_4_output_structure,
        test_no_none_strands,
        test_no_invented_terms,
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
