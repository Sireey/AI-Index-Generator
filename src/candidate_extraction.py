"""
Phase 3: Candidate Concept Extraction

This module extracts candidate index terms from the enriched text.
Over-generation is allowed - candidates will be filtered in Phase 4.

Sources for candidates:
- Headings and titles
- Objectives ("children will...")
- Skills Overview sections
- Scope & Sequence references
- Bold/emphasized terms (if detectable)
- Repeated pedagogical terms

NO promotion to final index terms yet - that happens in Phase 4.

Input: outputs/phase_2_enriched.json
Output: outputs/phase_3_candidates.json
"""

import json
import re
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional
from collections import defaultdict

import yaml


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_config_hash(config: dict) -> str:
    """Generate hash of config for determinism tracking."""
    config_str = json.dumps(config, sort_keys=True)
    return hashlib.md5(config_str.encode()).hexdigest()[:8]


class Phase3Logger:
    """JSONL logger for Phase 3 operations."""

    def __init__(self, log_path: str = "logs/phase_3.log"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text("")

    def log(self, event: str, **kwargs):
        """Write a log entry."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "phase": 3,
            "event": event,
            **kwargs
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


def normalize_term(term: str) -> str:
    """
    Normalize a candidate term for deduplication.

    - Lowercase
    - Strip whitespace
    - Normalize internal whitespace
    - Remove trailing punctuation
    """
    term = term.lower().strip()
    term = re.sub(r'\s+', ' ', term)
    term = re.sub(r'[.,;:!?]+$', '', term)
    return term


def extract_noun_phrases(text: str) -> list[str]:
    """
    Extract potential noun phrases that could be index terms.
    Uses pattern matching, not NLP libraries.

    Patterns:
    - Capitalized phrases (2-4 words)
    - Terms following "the" or "a/an"
    - Compound terms with hyphens
    """
    candidates = []

    # Pattern 1: Capitalized multi-word phrases (e.g., "Phonemic Awareness")
    # Matches 2-5 capitalized words in sequence
    cap_pattern = r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4})\b'
    for match in re.finditer(cap_pattern, text):
        phrase = match.group(1)
        # Filter out common non-index phrases
        if not is_excluded_phrase(phrase):
            candidates.append(phrase)

    # Pattern 2: Hyphenated compound terms (e.g., "letter-sound")
    hyphen_pattern = r'\b([a-zA-Z]+-[a-zA-Z]+(?:-[a-zA-Z]+)?)\b'
    for match in re.finditer(hyphen_pattern, text):
        candidates.append(match.group(1))

    return candidates


def is_excluded_phrase(phrase: str) -> bool:
    """
    Check if a phrase should be excluded from candidates.
    """
    excluded = {
        # Common non-index phrases
        "the", "this", "that", "these", "those",
        "page", "pages", "unit", "lesson", "week", "day",
        "children", "students", "teacher", "teachers",
        # Program-specific exclusions
        "zaner bloser", "superkids", "super kids",
        # Time/date patterns
        "monday", "tuesday", "wednesday", "thursday", "friday",
        # Generic terms
        "see also", "see page", "continued",
    }

    phrase_lower = phrase.lower()

    # Check exact matches
    if phrase_lower in excluded:
        return True

    # Check if starts with excluded words
    excluded_starts = ["the ", "this ", "that ", "a ", "an "]
    for start in excluded_starts:
        if phrase_lower.startswith(start):
            return True

    return False


def extract_skill_terms(text: str) -> list[str]:
    """
    Extract educational skill terms commonly found in teacher's guides.
    """
    candidates = []

    # Phonics/phonemic terms
    phonics_patterns = [
        r'\b(phonemic\s+awareness)\b',
        r'\b(phonological\s+awareness)\b',
        r'\b(phonics)\b',
        r'\b(phoneme\s+\w+)\b',  # phoneme blending, phoneme segmentation
        r'\b(letter[- ]sound\s+\w*)\b',
        r'\b(sound[- ]spelling)\b',
        r'\b(decoding)\b',
        r'\b(encoding)\b',
        r'\b(blending)\b',
        r'\b(segmenting)\b',
        r'\b(segmentation)\b',
    ]

    # Reading comprehension terms
    reading_patterns = [
        r'\b(reading\s+comprehension)\b',
        r'\b(fluency)\b',
        r'\b(vocabulary)\b',
        r'\b(sight\s+words?)\b',
        r'\b(high[- ]frequency\s+words?)\b',
        r'\b(memory\s+words?)\b',
        r'\b(decodable\s+text)\b',
        r'\b(shared\s+reading)\b',
        r'\b(guided\s+reading)\b',
        r'\b(independent\s+reading)\b',
        r'\b(oral\s+reading)\b',
        r'\b(choral\s+reading)\b',
    ]

    # Writing terms
    writing_patterns = [
        r'\b(handwriting)\b',
        r'\b(letter\s+formation)\b',
        r'\b(spelling)\b',
        r'\b(grammar)\b',
        r'\b(punctuation)\b',
        r'\b(capitalization)\b',
        r'\b(sentence\s+writing)\b',
        r'\b(narrative\s+writing)\b',
        r'\b(opinion\s+writing)\b',
        r'\b(informative\s+writing)\b',
    ]

    # Comprehension strategies
    comprehension_patterns = [
        r'\b(main\s+idea)\b',
        r'\b(supporting\s+details?)\b',
        r'\b(cause\s+and\s+effect)\b',
        r'\b(compare\s+and\s+contrast)\b',
        r'\b(sequence)\b',
        r'\b(sequencing)\b',
        r'\b(making\s+predictions?)\b',
        r'\b(drawing\s+conclusions?)\b',
        r'\b(making\s+inferences?)\b',
        r'\b(summarizing)\b',
        r'\b(retelling)\b',
        r'\b(story\s+elements?)\b',
        r'\b(characters?)\b',
        r'\b(setting)\b',
        r'\b(plot)\b',
        r'\b(problem\s+and\s+solution)\b',
    ]

    # Word analysis
    word_analysis_patterns = [
        r'\b(syllables?)\b',
        r'\b(syllabication)\b',
        r'\b(prefixes?)\b',
        r'\b(suffixes?)\b',
        r'\b(root\s+words?)\b',
        r'\b(base\s+words?)\b',
        r'\b(compound\s+words?)\b',
        r'\b(contractions?)\b',
        r'\b(plurals?)\b',
        r'\b(irregular\s+plurals?)\b',
        r'\b(verb\s+tenses?)\b',
        r'\b(past\s+tense)\b',
        r'\b(present\s+tense)\b',
    ]

    # Combine all patterns
    all_patterns = (phonics_patterns + reading_patterns + writing_patterns +
                    comprehension_patterns + word_analysis_patterns)

    text_lower = text.lower()
    for pattern in all_patterns:
        for match in re.finditer(pattern, text_lower, re.IGNORECASE):
            candidates.append(match.group(1))

    return candidates


def extract_objective_terms(text: str) -> list[str]:
    """
    Extract terms from objective statements.
    "Children will [verb] [concept]"
    """
    candidates = []

    # Pattern: "children will [verb] [object]"
    obj_pattern = r'children\s+will\s+(\w+)\s+(.{5,50}?)(?:\.|,|;|$)'
    for match in re.finditer(obj_pattern, text.lower()):
        verb = match.group(1)
        obj = match.group(2).strip()

        # Extract the concept from the object
        # Skip very generic objects
        if len(obj) > 5 and not obj.startswith('the '):
            candidates.append(obj)

    return candidates


def extract_heading_terms(text: str) -> list[str]:
    """
    Extract terms that appear to be headings or section titles.
    """
    candidates = []

    # Pattern: All caps words (likely headings)
    caps_pattern = r'\b([A-Z]{2,}(?:\s+[A-Z]{2,})*)\b'
    for match in re.finditer(caps_pattern, text):
        term = match.group(1).title()  # Convert to title case
        if len(term) > 2 and not is_excluded_phrase(term):
            candidates.append(term)

    # Pattern: Words followed by colon (section headers)
    colon_pattern = r'\b([A-Z][a-zA-Z\s]{2,30}):\s'
    for match in re.finditer(colon_pattern, text):
        term = match.group(1).strip()
        if not is_excluded_phrase(term):
            candidates.append(term)

    return candidates


def extract_candidates_from_page(page_data: dict, logger: Phase3Logger) -> list[dict]:
    """
    Extract all candidate terms from a single page.

    Returns list of candidate dicts with term and source info.
    """
    text = page_data["text"]
    page_num = page_data["page"]
    unit = page_data.get("unit")
    section_type = page_data.get("section_type", "unknown")

    candidates = []

    # Extract from different sources
    noun_phrases = extract_noun_phrases(text)
    skill_terms = extract_skill_terms(text)
    objective_terms = extract_objective_terms(text)
    heading_terms = extract_heading_terms(text)

    # Combine all with source tracking
    for term in noun_phrases:
        candidates.append({"term": term, "source": "noun_phrase"})

    for term in skill_terms:
        candidates.append({"term": term, "source": "skill_term"})

    for term in objective_terms:
        candidates.append({"term": term, "source": "objective"})

    for term in heading_terms:
        candidates.append({"term": term, "source": "heading"})

    # Add page context to each candidate
    for c in candidates:
        c["page"] = page_num
        c["unit"] = unit
        c["section_type"] = section_type

    logger.log("page_extracted",
               page=page_num,
               noun_phrases=len(noun_phrases),
               skill_terms=len(skill_terms),
               objective_terms=len(objective_terms),
               heading_terms=len(heading_terms),
               total=len(candidates))

    return candidates


def aggregate_candidates(all_candidates: list[dict], logger: Phase3Logger) -> list[dict]:
    """
    Aggregate candidates across all pages, tracking evidence.

    Returns deduplicated list with evidence counts and locations.
    """
    # Group by normalized term
    term_data = defaultdict(lambda: {
        "occurrences": [],
        "sources": set(),
        "units": set(),
        "section_types": set()
    })

    for c in all_candidates:
        normalized = normalize_term(c["term"])
        if len(normalized) < 2:  # Skip very short terms
            continue

        data = term_data[normalized]
        data["display_form"] = c["term"]  # Keep one display form
        data["occurrences"].append({
            "page": c["page"],
            "unit": c["unit"],
            "section_type": c["section_type"]
        })
        data["sources"].add(c["source"])
        if c["unit"] is not None:
            data["units"].add(c["unit"])
        data["section_types"].add(c["section_type"])

    # Convert to list format
    aggregated = []
    for normalized, data in term_data.items():
        aggregated.append({
            "candidate_term": data["display_form"],
            "normalized": normalized,
            "evidence_count": len(data["occurrences"]),
            "sources": sorted(data["sources"]),
            "units": sorted(data["units"]),
            "section_types": sorted(data["section_types"]),
            "occurrences": data["occurrences"]
        })

    # Sort by evidence count (descending)
    aggregated.sort(key=lambda x: x["evidence_count"], reverse=True)

    logger.log("aggregation_complete",
               unique_terms=len(aggregated),
               total_occurrences=len(all_candidates))

    return aggregated


def run_phase_3(input_path: str = "outputs/phase_2_enriched.json",
                output_path: str = "outputs/phase_3_candidates.json",
                config_path: str = "config.yaml") -> list[dict]:
    """
    Execute Phase 3: Candidate Concept Extraction.
    """
    # Load configuration
    config = load_config(config_path)
    config_hash = get_config_hash(config)

    # Initialize logger
    logger = Phase3Logger()
    logger.log("phase_start", config_hash=config_hash)

    # Load Phase 2 output
    with open(input_path, "r", encoding="utf-8") as f:
        phase2_data = json.load(f)

    pages = phase2_data["pages"]
    logger.log("input_loaded", page_count=len(pages))

    # Extract candidates from each page
    all_candidates = []
    for page_data in pages:
        page_candidates = extract_candidates_from_page(page_data, logger)
        all_candidates.extend(page_candidates)

    logger.log("extraction_complete", total_raw_candidates=len(all_candidates))

    # Aggregate and deduplicate
    aggregated = aggregate_candidates(all_candidates, logger)

    # Calculate statistics
    stats = {
        "total_unique_candidates": len(aggregated),
        "total_occurrences": len(all_candidates),
        "by_evidence_count": {
            "1": sum(1 for c in aggregated if c["evidence_count"] == 1),
            "2-3": sum(1 for c in aggregated if 2 <= c["evidence_count"] <= 3),
            "4-10": sum(1 for c in aggregated if 4 <= c["evidence_count"] <= 10),
            "10+": sum(1 for c in aggregated if c["evidence_count"] > 10),
        },
        "by_source": {},
        "top_20_by_frequency": [
            {"term": c["candidate_term"], "count": c["evidence_count"]}
            for c in aggregated[:20]
        ]
    }

    # Count by source
    for c in aggregated:
        for source in c["sources"]:
            stats["by_source"][source] = stats["by_source"].get(source, 0) + 1

    logger.log("statistics", **stats)

    # Prepare output
    output = {
        "metadata": {
            "phase": 3,
            "source": input_path,
            "config_hash": config_hash,
            "extraction_timestamp": datetime.now().isoformat(),
            "statistics": stats
        },
        "candidates": aggregated
    }

    # Write output
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    logger.log("output_written", path=output_path)
    logger.log("phase_complete")

    return aggregated


def print_sample_output(candidates: list[dict], num_candidates: int = 30):
    """Print sample output for verification."""
    print("\n" + "="*70)
    print("PHASE 3 SAMPLE OUTPUT - TOP CANDIDATES BY FREQUENCY")
    print("="*70)

    for i, c in enumerate(candidates[:num_candidates], 1):
        print(f"\n{i}. {c['candidate_term']}")
        print(f"   Evidence: {c['evidence_count']} occurrences")
        print(f"   Units: {c['units']}")
        print(f"   Sources: {c['sources']}")

    print("\n" + "="*70)
    print(f"Total unique candidates: {len(candidates)}")

    # Distribution
    single = sum(1 for c in candidates if c["evidence_count"] == 1)
    multi = len(candidates) - single
    print(f"Single occurrence: {single}")
    print(f"Multiple occurrences: {multi}")
    print("="*70)


if __name__ == "__main__":
    candidates = run_phase_3()
    print_sample_output(candidates)
