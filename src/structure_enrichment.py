"""
Phase 2: Structure & Metadata Enrichment

This module enriches extracted text with structural metadata:
- Unit identification
- Lesson identification
- Instructional strand (Word Work, Reading, Writing)
- Section type classification

Uses heuristics only - NO LLMs.

Input: outputs/phase_1_pages.json
Output: outputs/phase_2_enriched.json
"""

import json
import re
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_config_hash(config: dict) -> str:
    """Generate hash of config for determinism tracking."""
    config_str = json.dumps(config, sort_keys=True)
    return hashlib.md5(config_str.encode()).hexdigest()[:8]


class Phase2Logger:
    """JSONL logger for Phase 2 operations."""
    
    def __init__(self, log_path: str = "logs/phase_2.log"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text("")
    
    def log(self, event: str, **kwargs):
        """Write a log entry."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "phase": 2,
            "event": event,
            **kwargs
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


def detect_unit(text: str) -> Optional[int]:
    """
    Detect unit number from text.
    
    Patterns:
    - "U N I T 3" (spaced)
    - "Unit 3"
    - "UNIT 3"
    
    Returns:
        Unit number if found, None otherwise
    """
    # Pattern 1: Spaced "U N I T X"
    match = re.search(r'U\s*N\s*I\s*T\s+(\d+)', text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    
    # Pattern 2: "Unit X" or "UNIT X"
    match = re.search(r'\bUnit\s+(\d+)\b', text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    
    return None


def detect_lesson(text: str) -> Optional[int]:
    """
    Detect lesson number from text.
    
    Patterns:
    - "L E S S O N 3" (spaced)
    - "Lesson 3"
    - "Unit X, Lesson Y"
    
    Returns:
        Lesson number if found, None otherwise
    """
    # Pattern 1: Spaced "L E S S O N X"
    match = re.search(r'L\s*E\s*S\s*S\s*O\s*N\s+(\d+)', text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    
    # Pattern 2: "Lesson X"
    match = re.search(r'\bLesson\s+(\d+)\b', text, re.IGNORECASE)
    if match:
        return int(match.group(1))
    
    return None


def detect_strand(text: str) -> Optional[str]:
    """
    Detect instructional strand from text.
    
    Strands:
    - Word Work: phonemic awareness, phonics, decoding, encoding, spelling
    - Reading: shared reading, comprehension, vocabulary, reader
    - Writing: writing, grammar, opinion, narrative
    
    Returns:
        Strand name if detected, None otherwise
    """
    text_lower = text.lower()
    
    # Word Work indicators (check first as it's most specific)
    word_work_patterns = [
        r'\bword\s*work\b',
        r'\bphonemic\s+awareness\b',
        r'\bphonics\b',
        r'\bdecoding\b',
        r'\bencoding\b',
        r'\bspelling\b',
        r'\bletter[- ]sound\b',
        r'\bphoneme\b',
        r'\barticulation\b',
    ]
    for pattern in word_work_patterns:
        if re.search(pattern, text_lower):
            return "Word Work"
    
    # Writing indicators
    writing_patterns = [
        r'\bwriting\b(?!\s+program)',  # "writing" but not "writing program"
        r'\bgrammar\b',
        r'\bopinion\b',
        r'\bnarrative\b',
        r'\bwriting\s+rubric',
        r'\bguided\s+writing\b',
    ]
    for pattern in writing_patterns:
        if re.search(pattern, text_lower):
            return "Writing"
    
    # Reading indicators
    reading_patterns = [
        r'\breading\b(?!\s+program)',  # "reading" but not "reading program"
        r'\bshared\s+reading\b',
        r'\bcomprehension\b',
        r'\bvocabulary\b',
        r'\breader\b',
        r'\bfluency\b',
        r'\boral\s+reading\b',
    ]
    for pattern in reading_patterns:
        if re.search(pattern, text_lower):
            return "Reading"
    
    return None


def detect_section_type(text: str) -> str:
    """
    Classify the section type based on content patterns.
    
    Section types:
    - objective: Learning goals, "children will..."
    - primary_instruction: Core teaching content
    - guided_practice: Practice activities with teacher support
    - independent_practice: Student practice activities
    - assessment: Rubrics, evaluation criteria
    - reference: Overviews, best practices, unit plans
    
    Returns:
        Section type string
    """
    text_lower = text.lower()
    
    # Reference sections (check first - these are meta/overview content)
    reference_patterns = [
        r'\bbest\s+practices\b',
        r'\bunit\s+plan\b',
        r'\bskills\s+overview\b',
        r'\bunit\s+organization\b',
        r'\bprogram\s+materials\b',
        r'\btable\s+of\s+contents\b',
        r'\bdifferentiated\s+instruction\b',
        r'\bteacher\'?s?\s+guide\b',
        r'\bhand\s+motions\b',
        r'\bbig\s+topic\b',
    ]
    for pattern in reference_patterns:
        if re.search(pattern, text_lower):
            return "reference"
    
    # Assessment sections
    assessment_patterns = [
        r'\brubric\b',
        r'\bassessment\b',
        r'\bevaluat',
        r'\bscoring\b',
    ]
    for pattern in assessment_patterns:
        if re.search(pattern, text_lower):
            return "assessment"
    
    # Objective sections
    objective_patterns = [
        r'\bchildren\s+will\b',
        r'\bstudents\s+will\b',
        r'\bobjective\b',
        r'\blearning\s+goal\b',
        r'\bby\s+the\s+end\b',
    ]
    for pattern in objective_patterns:
        if re.search(pattern, text_lower):
            return "objective"
    
    # Guided practice sections
    guided_practice_patterns = [
        r'\bguided\s+practice\b',
        r'\bpractice\s+with\s+children\b',
        r'\btogether\b.*\bpractice\b',
        r'\bwork\s+together\b',
    ]
    for pattern in guided_practice_patterns:
        if re.search(pattern, text_lower):
            return "guided_practice"
    
    # Independent practice
    independent_patterns = [
        r'\bindependent\s+practice\b',
        r'\bon\s+their\s+own\b',
        r'\bfamily:?\s+children\b',  # Take-home activities
    ]
    for pattern in independent_patterns:
        if re.search(pattern, text_lower):
            return "independent_practice"
    
    # Primary instruction (default for teaching content)
    instruction_patterns = [
        r'\bintroduce\b',
        r'\bexplain\b',
        r'\bdemonstrate\b',
        r'\bmodel\b',
        r'\bteach\b',
        r'\bshow\s+children\b',
        r'\btell\s+children\b',
        r'\bdisplay\b',
        r'\bmaterials:',
        r'\btime:\s*\d+',
    ]
    for pattern in instruction_patterns:
        if re.search(pattern, text_lower):
            return "primary_instruction"
    
    # Default to primary_instruction if we have unit/lesson markers
    if detect_unit(text) or detect_lesson(text):
        return "primary_instruction"
    
    return "unknown"


def enrich_page(page_data: dict, prev_unit: Optional[int], prev_section_type: Optional[str],
                logger: Phase2Logger) -> dict:
    """
    Enrich a single page with structural metadata.
    
    Args:
        page_data: Page dict from Phase 1 output
        prev_unit: Previous page's unit (for inheritance)
        prev_section_type: Previous page's section type (for monotonicity check)
        logger: Logger instance
    
    Returns:
        Enriched page dict
    """
    text = page_data["text"]
    page_num = page_data["page"]
    
    # Detect unit
    detected_unit = detect_unit(text)
    
    # Detect strand
    strand = detect_strand(text)
    
    # Detect section type
    section_type = detect_section_type(text)
    
    # Determine final unit value with relaxed monotonicity
    if detected_unit is not None:
        unit = detected_unit
        
        # Check for unit decrease - warn only if in instructional sections
        if prev_unit is not None and detected_unit < prev_unit:
            if section_type not in ("reference", "unknown"):
                logger.log("warning_unit_decrease_instructional",
                           page=page_num,
                           prev_unit=prev_unit,
                           detected_unit=detected_unit,
                           section_type=section_type)
            else:
                logger.log("unit_decrease_allowed",
                           page=page_num,
                           prev_unit=prev_unit,
                           detected_unit=detected_unit,
                           section_type=section_type)
    else:
        # Inherit from previous
        unit = prev_unit
    
    # Log detection results
    logger.log("page_enriched", 
               page=page_num,
               unit=unit,
               strand=strand,
               section_type=section_type,
               unit_detected=detected_unit is not None)
    
    return {
        "page": page_num,
        "pdf_page": page_data["pdf_page"],
        "unit": unit,
        "lesson": None,
        "lesson_status": "not_inferred_phase_2",
        "strand": strand,
        "section_type": section_type,
        "text": text
    }


def run_phase_2(input_path: str = "outputs/phase_1_pages.json",
                output_path: str = "outputs/phase_2_enriched.json",
                config_path: str = "config.yaml") -> list[dict]:
    """
    Execute Phase 2: Structure & Metadata Enrichment.
    
    Args:
        input_path: Path to Phase 1 output
        output_path: Path for Phase 2 output
        config_path: Path to configuration file
    
    Returns:
        List of enriched pages
    """
    # Load configuration
    config = load_config(config_path)
    config_hash = get_config_hash(config)
    
    # Initialize logger
    logger = Phase2Logger()
    logger.log("phase_start", config_hash=config_hash)
    
    # Load Phase 1 output
    with open(input_path, "r", encoding="utf-8") as f:
        phase1_data = json.load(f)
    
    pages = phase1_data["pages"]
    logger.log("input_loaded", page_count=len(pages))
    
    # Enrich each page
    enriched_pages = []
    prev_unit = None
    prev_section_type = None
    
    for page_data in pages:
        enriched = enrich_page(page_data, prev_unit, prev_section_type, logger)
        enriched_pages.append(enriched)
        
        # Update previous values for inheritance
        if enriched["unit"] is not None:
            prev_unit = enriched["unit"]
        prev_section_type = enriched["section_type"]
    
    # Calculate statistics
    stats = {
        "total_pages": len(enriched_pages),
        "pages_with_unit": sum(1 for p in enriched_pages if p["unit"] is not None),
        "pages_with_lesson": 0,  # Lesson inference deferred to later phase
        "lesson_status": "not_inferred_phase_2",
        "pages_with_strand": sum(1 for p in enriched_pages if p["strand"] is not None),
        "units_found": sorted(set(p["unit"] for p in enriched_pages if p["unit"] is not None)),
        "strands_found": sorted(set(p["strand"] for p in enriched_pages if p["strand"] is not None)),
        "section_types": {}
    }
    
    for p in enriched_pages:
        st = p["section_type"]
        stats["section_types"][st] = stats["section_types"].get(st, 0) + 1
    
    logger.log("enrichment_complete", **stats)
    
    # Prepare output
    output = {
        "metadata": {
            "phase": 2,
            "source": input_path,
            "config_hash": config_hash,
            "enrichment_timestamp": datetime.now().isoformat(),
            "statistics": stats
        },
        "pages": enriched_pages
    }
    
    # Write output
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    logger.log("output_written", path=output_path)
    logger.log("phase_complete")
    
    return enriched_pages


def print_sample_output(pages: list[dict], num_pages: int = 15):
    """Print sample output for verification."""
    print("\n" + "="*70)
    print("PHASE 2 SAMPLE OUTPUT")
    print("="*70)
    
    for page_data in pages[:num_pages]:
        print(f"\nPage {page_data['page']} | Unit: {page_data['unit']} | "
              f"Lesson: {page_data['lesson']} | Strand: {page_data['strand']} | "
              f"Type: {page_data['section_type']}")
        print(f"  Text: {page_data['text'][:100]}...")
    
    print("\n" + "="*70)
    
    # Print statistics
    units = set(p["unit"] for p in pages if p["unit"] is not None)
    strands = set(p["strand"] for p in pages if p["strand"] is not None)
    section_types = {}
    for p in pages:
        st = p["section_type"]
        section_types[st] = section_types.get(st, 0) + 1
    
    print(f"Total pages: {len(pages)}")
    print(f"Units found: {sorted(units)}")
    print(f"Strands found: {sorted(strands)}")
    print(f"Section types: {section_types}")
    print("="*70)


if __name__ == "__main__":
    pages = run_phase_2()
    print_sample_output(pages)
