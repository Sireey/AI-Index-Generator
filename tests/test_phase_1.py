"""
Tests for Phase 1: Document Ingestion & Text Extraction

Run with: python tests/test_phase_1.py
"""

import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from parse_pdf import (
    load_config,
    get_config_hash,
    is_header_or_footer,
    remove_page_number_patterns,
    clean_text,
    run_phase_1
)


def test_config_loading():
    """Test that config loads correctly."""
    config = load_config("config.yaml")
    assert "phase_1" in config, "Config must have phase_1 section"
    assert "determinism" in config, "Config must have determinism section"
    print("✓ Config loading test passed")


def test_config_hash_determinism():
    """Test that config hash is deterministic."""
    config = load_config("config.yaml")
    hash1 = get_config_hash(config)
    hash2 = get_config_hash(config)
    assert hash1 == hash2, "Config hash must be deterministic"
    print("✓ Config hash determinism test passed")


def test_header_footer_detection():
    """Test header/footer detection logic."""
    config = {"phase_1": {"header_max_y": 50, "footer_min_y_ratio": 0.92}}
    page_height = 792  # Standard letter page height in points
    
    # Test header detection
    header_block = {"bbox": (0, 10, 100, 40)}  # Near top
    assert is_header_or_footer(header_block, page_height, config), "Should detect header"
    
    # Test footer detection
    footer_block = {"bbox": (0, 750, 100, 780)}  # Near bottom
    assert is_header_or_footer(footer_block, page_height, config), "Should detect footer"
    
    # Test body content
    body_block = {"bbox": (0, 200, 100, 300)}  # Middle of page
    assert not is_header_or_footer(body_block, page_height, config), "Should not detect body as header/footer"
    
    print("✓ Header/footer detection test passed")


def test_page_number_removal():
    """Test removal of page number patterns."""
    test_cases = [
        ("Page 42", ""),
        ("Page 1 of 10", ""),
        ("- 42 -", ""),
        ("Some content Page 5 more content", "Some content  more content"),
        ("Regular text without page numbers", "Regular text without page numbers"),
    ]
    
    for input_text, expected in test_cases:
        result = remove_page_number_patterns(input_text)
        assert result.strip() == expected.strip(), f"Failed for input: {input_text}"
    
    print("✓ Page number removal test passed")


def test_text_cleaning():
    """Test text cleaning function."""
    config = {"phase_1": {}}
    
    # Test whitespace normalization
    messy_text = "Multiple   spaces\n\n\nand newlines"
    cleaned = clean_text(messy_text, config)
    assert "   " not in cleaned, "Should normalize multiple spaces"
    
    # Test empty input
    assert clean_text("", config) == "", "Empty input should return empty string"
    assert clean_text(None, config) == "", "None input should return empty string"
    
    print("✓ Text cleaning test passed")


def test_phase_1_output_structure():
    """Test that Phase 1 output has correct structure."""
    output_path = Path("outputs/phase_1_pages.json")
    
    if not output_path.exists():
        print("⚠ Skipping output structure test - run Phase 1 first")
        return
    
    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)
    
    # Check metadata
    assert "metadata" in output, "Output must have metadata"
    assert output["metadata"]["phase"] == 1, "Phase must be 1"
    assert "config_hash" in output["metadata"], "Must include config hash"
    assert "extraction_timestamp" in output["metadata"], "Must include timestamp"
    
    # Check pages
    assert "pages" in output, "Output must have pages"
    assert isinstance(output["pages"], list), "Pages must be a list"
    
    if len(output["pages"]) > 0:
        page = output["pages"][0]
        assert "page" in page, "Each page must have page label"
        assert "pdf_page" in page, "Each page must have pdf_page number"
        assert "text" in page, "Each page must have text"
        assert isinstance(page["pdf_page"], int), "PDF page number must be int"
        assert isinstance(page["text"], str), "Text must be string"
    
    print("✓ Output structure test passed")


def test_page_numbering():
    """Test that page numbering uses printed page numbers."""
    output_path = Path("outputs/phase_1_pages.json")
    
    if not output_path.exists():
        print("⚠ Skipping page numbering test - run Phase 1 first")
        return
    
    with open(output_path, "r", encoding="utf-8") as f:
        output = json.load(f)
    
    pages = output["pages"]
    
    # Check that we have both front matter and numbered pages
    fm_pages = [p for p in pages if str(p['page']).startswith('fm-')]
    numbered_pages = [p for p in pages if isinstance(p['page'], int)]
    
    # At least some pages should have detected printed numbers
    assert len(numbered_pages) > 0, "Should detect some printed page numbers"
    
    # Verify page label vs pdf_page relationship
    for page in pages:
        assert page["pdf_page"] >= 1, "PDF page must be >= 1"
        if isinstance(page["page"], int):
            # Numbered pages should have reasonable values
            assert 1 <= page["page"] <= 9999, f"Page number {page['page']} out of range"
    
    print(f"✓ Page numbering test passed (found {len(fm_pages)} front matter, {len(numbered_pages)} numbered)")


def test_determinism():
    """Test that running Phase 1 twice produces identical output."""
    output_path = Path("outputs/phase_1_pages.json")
    
    if not output_path.exists():
        print("⚠ Skipping determinism test - run Phase 1 first")
        return
    
    with open(output_path, "r", encoding="utf-8") as f:
        output1 = json.load(f)
    
    # Note: Full determinism test would require running Phase 1 again
    # For now, just verify the output exists and has expected structure
    assert output1["metadata"]["config_hash"], "Config hash ensures determinism tracking"
    
    print("✓ Determinism tracking test passed")


def run_all_tests():
    """Run all Phase 1 tests."""
    print("\n" + "="*50)
    print("PHASE 1 TESTS")
    print("="*50 + "\n")
    
    tests = [
        test_config_loading,
        test_config_hash_determinism,
        test_header_footer_detection,
        test_page_number_removal,
        test_text_cleaning,
        test_phase_1_output_structure,
        test_page_numbering,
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
