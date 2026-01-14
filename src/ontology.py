"""
Phase 4: Bootstrapped Ontology Freeze

This module promotes candidates to canonical index terms based on promotion rules.
NO new terms are invented - only candidates from Phase 3 can be promoted.

Promotion Rules:
1. Appears in Skills Overview OR Scope & Sequence sections, OR
2. Appears in >=2 units AND appears in instructional sections

CRITICAL: Terms with Strand=None are NOT promoted (rejected_due_to_missing_strand).
This is the final ontology gate - Phase 5 must NOT discover or infer ontology membership.

Output includes:
- Canonical term ID
- Display form
- Aliases (variant forms)
- Associated strand (REQUIRED - no None allowed)
- Confidence score

Input: outputs/phase_3_candidates.json
Output: outputs/phase_4_ontology.json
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


class Phase4Logger:
    """JSONL logger for Phase 4 operations."""

    def __init__(self, log_path: str = "logs/phase_4.log"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text("")

    def log(self, event: str, **kwargs):
        """Write a log entry."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "phase": 4,
            "event": event,
            **kwargs
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


# Exclusion list for non-index terms
EXCLUDED_TERMS = {
    # Publisher/product names
    "zaner-bloser", "zaner bloser", "superkids", "super kids",
    "super-duper", "getty images", "getty images plus",
    "shutterstock", "istock",

    # Generic/structural terms
    "unit", "lesson", "week", "day", "page", "pages",
    "materials", "time", "minutes", "min",
    "book title", "story title",

    # OCR artifacts and noise
    "on on on on on", "pm pm", "am am",

    # Too generic
    "say", "tell", "ask", "show", "have", "make",
    "children", "students", "teacher", "teachers",
    "practice", "review", "introduce", "display",

    # Materials, UI labels, assets, and activity names (NOT pedagogical concepts)
    "warm-up", "warm-ups", "warm up", "warm ups", "daily warm",
    "know cards", "know card",
    "big topic", "big topics", "big topic photo", "big topic photos",
    "decodable library", "decodable library books", "decodable library book",
    "duper magazine", "duper magazines", "super-duper magazine",
    "small-group", "small group", "small-groups", "small groups",
    "read-aloud", "read-alouds", "read aloud", "read alouds",
    "differentiated instruction",
    "knowledge building",
    "key vocabulary",
    "daily warm-up", "daily warm-ups",
    "anchor chart", "anchor charts",
    "word cards", "word card",
    "picture cards", "picture card",
    "letter cards", "letter card",
    "sound cards", "sound card",
    "flip chart", "flip charts",
    "poster", "posters",
    "workbook", "workbooks",
    "student book", "student books",
    "teacher guide", "teacher guides",
    "activity page", "activity pages",
}

# Protected domain terms that must NOT be singularized/stemmed
# These are discipline-level terms where the 's' is part of the word, not a plural
PROTECTED_TERMS = {
    # Core literacy domain terms
    "phonics",
    "mathematics",
    "linguistics",
    "ethics",
    "physics",
    "graphics",
    "semantics",
    "pragmatics",
    "morphophonemics",
    "orthographics",
    
    # Curriculum/pedagogy terms
    "conventions",
    "mechanics",
    "basics",
    "academics",
    "athletics",
    "dynamics",
    "electronics",
    "economics",
    "statistics",
    "classics",
}

# High-value instructional section types for promotion
INSTRUCTIONAL_SECTIONS = {
    "primary_instruction",
    "guided_practice",
    "independent_practice",
    "objective",
    "assessment"
}

# Overview/reference sections that indicate curriculum importance
OVERVIEW_SECTIONS = {
    "reference"  # Skills Overview, Scope & Sequence are classified as reference
}


def generate_term_id(term: str) -> str:
    """
    Generate a canonical ID from a term.

    - Lowercase
    - Replace spaces with underscores
    - Remove special characters
    """
    term_id = term.lower().strip()
    term_id = re.sub(r'\s+', '_', term_id)
    term_id = re.sub(r'[^a-z0-9_]', '', term_id)
    return term_id


def is_excluded_term(normalized: str) -> bool:
    """Check if a term should be excluded from the ontology."""
    if normalized in EXCLUDED_TERMS:
        return True

    # Exclude very short terms
    if len(normalized) < 3:
        return True

    # Exclude terms that are just numbers or dates
    if re.match(r'^[\d\s/\-]+$', normalized):
        return True

    # Exclude terms with repeated words (OCR artifacts)
    words = normalized.split()
    if len(words) > 2 and len(set(words)) == 1:
        return True

    return False


def infer_strand(candidate: dict) -> Optional[str]:
    """
    Infer the instructional strand for a candidate term.

    Based on the term itself and where it appears.
    Returns None if strand cannot be determined - such terms will NOT be promoted.
    """
    term_lower = candidate["normalized"]

    # Word Work indicators
    word_work_terms = [
        "phonemic", "phonological", "phonics", "phoneme",
        "decoding", "encoding", "spelling", "letter",
        "sound", "blending", "segmenting", "syllable",
        "memory word", "high-frequency", "sight word",
        "consonant", "vowel", "digraph", "blend",
        "prefix", "suffix", "word family", "onset", "rime",
        "alphabetic", "alphabet"
    ]
    for ww in word_work_terms:
        if ww in term_lower:
            return "Word Work"

    # Writing indicators
    writing_terms = [
        "writing", "grammar", "handwriting", "punctuation",
        "capitalization", "sentence", "narrative", "opinion",
        "informative", "composition", "draft", "edit",
        "revise", "publish", "conventions"
    ]
    for wt in writing_terms:
        if wt in term_lower:
            return "Writing"

    # Reading indicators
    reading_terms = [
        "reading", "comprehension", "fluency", "vocabulary",
        "reader", "retelling", "summarizing", "main idea",
        "character", "setting", "plot", "inference",
        "prediction", "text structure", "genre", "fiction",
        "nonfiction", "author", "illustrator", "story",
        "passage", "text", "oral"
    ]
    for rt in reading_terms:
        if rt in term_lower:
            return "Reading"

    return None


def calculate_confidence(candidate: dict, promotion_reason: str) -> float:
    """
    Calculate confidence score for a promoted term.

    Factors:
    - Evidence count
    - Number of units
    - Source diversity
    - Promotion reason
    """
    base_score = 0.5

    # Evidence count bonus (log scale)
    evidence = candidate["evidence_count"]
    if evidence >= 50:
        base_score += 0.25
    elif evidence >= 20:
        base_score += 0.20
    elif evidence >= 10:
        base_score += 0.15
    elif evidence >= 5:
        base_score += 0.10

    # Unit diversity bonus
    num_units = len(candidate["units"])
    if num_units >= 5:
        base_score += 0.15
    elif num_units >= 3:
        base_score += 0.10
    elif num_units >= 2:
        base_score += 0.05

    # Source diversity bonus
    num_sources = len(candidate["sources"])
    if num_sources >= 3:
        base_score += 0.10
    elif num_sources >= 2:
        base_score += 0.05

    # Promotion reason bonus
    if promotion_reason == "overview_section":
        base_score += 0.05

    # Cap at 0.99
    return min(0.99, round(base_score, 2))


def check_promotion_rule_1(candidate: dict) -> bool:
    """
    Rule 1: Appears in Skills Overview or Scope & Sequence sections.

    These are classified as 'reference' section type and indicate
    curriculum-level importance.
    """
    section_types = set(candidate.get("section_types", []))

    # Check if appears in reference sections (Skills Overview, etc.)
    if "reference" in section_types:
        # Additional check: should have meaningful evidence
        if candidate["evidence_count"] >= 2:
            return True

    return False


def check_promotion_rule_2(candidate: dict) -> bool:
    """
    Rule 2: Appears in >=2 units AND appears in instructional sections.
    """
    # Check unit count
    num_units = len(candidate.get("units", []))
    if num_units < 2:
        return False

    # Check for instructional section presence
    section_types = set(candidate.get("section_types", []))
    has_instructional = bool(section_types & INSTRUCTIONAL_SECTIONS)

    return has_instructional


def get_canonical_form(term: str) -> str:
    """
    Get the canonical (singular) form of a term for deduplication.

    Used to collapse singular/plural variants.
    Protected domain terms (phonics, mathematics, etc.) are NOT modified.
    """
    normalized = term.lower().strip()

    # Check protected terms first - these must not be stemmed
    if normalized in PROTECTED_TERMS:
        return normalized

    # Handle common plural patterns
    if normalized.endswith('ies') and len(normalized) > 4:
        # e.g., "strategies" -> "strategy"
        return normalized[:-3] + 'y'
    elif normalized.endswith('es') and len(normalized) > 3:
        # Check for -ses, -xes, -zes, -ches, -shes
        if normalized[-3] in 'sxz' or normalized[-4:-2] in ['ch', 'sh']:
            return normalized[:-2]
        # Otherwise just -es -> -e or nothing
        if normalized.endswith('es') and not normalized.endswith('ies'):
            return normalized[:-1]
    elif normalized.endswith('s') and len(normalized) > 2:
        # Simple plural: just remove 's'
        potential_singular = normalized[:-1]
        # Keep as-is if it would create an invalid word
        if not potential_singular.endswith('s'):
            return potential_singular

    return normalized


def build_variant_groups(candidates: list[dict]) -> dict[str, list[dict]]:
    """
    Group candidates by their canonical form to identify singular/plural variants.

    Returns dict mapping canonical form -> list of candidate dicts
    """
    groups = defaultdict(list)
    for c in candidates:
        canonical = get_canonical_form(c["normalized"])
        groups[canonical].append(c)
    return groups


def select_canonical_display(variants: list[dict]) -> dict:
    """
    From a group of variants, select one as canonical and merge evidence.

    Selection criteria:
    1. Prefer singular form
    2. Prefer higher evidence count
    3. Prefer form appearing in more units
    """
    if len(variants) == 1:
        return variants[0]

    # Sort by: singular first (shorter), then by evidence, then by units
    sorted_variants = sorted(
        variants,
        key=lambda x: (
            len(x["normalized"]),  # Shorter (singular) first
            -x["evidence_count"],  # Higher evidence
            -len(x["units"])  # More units
        )
    )

    canonical = sorted_variants[0].copy()

    # Merge evidence from all variants
    all_units = set()
    all_section_types = set()
    all_sources = set()
    total_evidence = 0

    for v in variants:
        all_units.update(v.get("units", []))
        all_section_types.update(v.get("section_types", []))
        all_sources.update(v.get("sources", []))
        total_evidence += v["evidence_count"]

    canonical["units"] = sorted(all_units)
    canonical["section_types"] = sorted(all_section_types)
    canonical["sources"] = sorted(all_sources)
    canonical["evidence_count"] = total_evidence
    canonical["_merged_from"] = [v["candidate_term"] for v in variants if v["candidate_term"] != canonical["candidate_term"]]

    return canonical


def find_aliases(canonical: dict, all_variants: list[dict]) -> list[str]:
    """
    Get alias display forms from variant group.
    """
    aliases = []
    for v in all_variants:
        if v["candidate_term"] != canonical["candidate_term"]:
            aliases.append(v["candidate_term"])
    return sorted(set(aliases))


def promote_candidates(candidates: list[dict], logger: Phase4Logger) -> list[dict]:
    """
    Apply promotion rules to filter candidates into ontology terms.

    CRITICAL: Terms with Strand=None are rejected (rejected_due_to_missing_strand).
    Singular/plural variants are collapsed at ontology time.

    Returns list of promoted terms with full metadata.
    """
    promoted = []
    rejected_excluded = 0
    rejected_rules = 0
    rejected_no_strand = 0
    collapsed_variants = 0

    # Step 1: Group variants (singular/plural)
    variant_groups = build_variant_groups(candidates)
    logger.log("variant_groups_built", num_groups=len(variant_groups))

    # Step 2: Process each canonical group
    processed_canonicals = set()

    for canonical_form, variants in variant_groups.items():
        # Select canonical representative and merge evidence
        merged_candidate = select_canonical_display(variants)

        if len(variants) > 1:
            collapsed_variants += len(variants) - 1
            logger.log("variants_collapsed",
                       canonical=canonical_form,
                       variants=[v["candidate_term"] for v in variants],
                       merged_evidence=merged_candidate["evidence_count"])

        normalized = merged_candidate["normalized"]

        # Skip if we've already processed this canonical form
        if canonical_form in processed_canonicals:
            continue
        processed_canonicals.add(canonical_form)

        # Check exclusions first
        if is_excluded_term(normalized):
            logger.log("candidate_excluded",
                       term=normalized,
                       reason="exclusion_list")
            rejected_excluded += 1
            continue

        # Check promotion rules
        rule1_pass = check_promotion_rule_1(merged_candidate)
        rule2_pass = check_promotion_rule_2(merged_candidate)

        if not (rule1_pass or rule2_pass):
            logger.log("candidate_rejected",
                       term=normalized,
                       evidence_count=merged_candidate["evidence_count"],
                       units=merged_candidate["units"],
                       section_types=merged_candidate["section_types"],
                       reason="promotion_rules_not_met")
            rejected_rules += 1
            continue

        # Determine promotion reason
        if rule1_pass:
            promotion_reason = "overview_section"
        else:
            promotion_reason = "multi_unit_instructional"

        # CRITICAL: Check strand - reject if None
        strand = infer_strand(merged_candidate)
        if strand is None:
            logger.log("candidate_rejected",
                       term=normalized,
                       evidence_count=merged_candidate["evidence_count"],
                       units=merged_candidate["units"],
                       section_types=merged_candidate["section_types"],
                       reason="rejected_due_to_missing_strand")
            rejected_no_strand += 1
            continue

        # Generate ontology entry
        term_id = generate_term_id(merged_candidate["candidate_term"])
        confidence = calculate_confidence(merged_candidate, promotion_reason)
        aliases = find_aliases(merged_candidate, variants)

        ontology_entry = {
            "id": term_id,
            "display": merged_candidate["candidate_term"],
            "normalized": normalized,
            "aliases": aliases,
            "strand": strand,  # GUARANTEED non-None at this point
            "confidence": confidence,
            "promotion_reason": promotion_reason,
            "evidence_count": merged_candidate["evidence_count"],
            "units": merged_candidate["units"],
            "section_types": merged_candidate["section_types"]
        }

        promoted.append(ontology_entry)

        logger.log("candidate_promoted",
                   term=normalized,
                   id=term_id,
                   strand=strand,
                   confidence=confidence,
                   reason=promotion_reason)

    logger.log("promotion_summary",
               total_candidates=len(candidates),
               variant_groups=len(variant_groups),
               collapsed_variants=collapsed_variants,
               promoted=len(promoted),
               rejected_excluded=rejected_excluded,
               rejected_rules=rejected_rules,
               rejected_no_strand=rejected_no_strand)

    return promoted


def run_phase_4(input_path: str = "outputs/phase_3_candidates.json",
                output_path: str = "outputs/phase_4_ontology.json",
                config_path: str = "config.yaml") -> list[dict]:
    """
    Execute Phase 4: Bootstrapped Ontology Freeze.
    """
    # Load configuration
    config = load_config(config_path)
    config_hash = get_config_hash(config)

    # Initialize logger
    logger = Phase4Logger()
    logger.log("phase_start", config_hash=config_hash)

    # Load Phase 3 output
    with open(input_path, "r", encoding="utf-8") as f:
        phase3_data = json.load(f)

    candidates = phase3_data["candidates"]
    logger.log("input_loaded", candidate_count=len(candidates))

    # Promote candidates
    ontology = promote_candidates(candidates, logger)

    # Sort by confidence (descending), then alphabetically
    ontology.sort(key=lambda x: (-x["confidence"], x["display"].lower()))

    # Calculate statistics
    stats = {
        "total_candidates": len(candidates),
        "promoted_terms": len(ontology),
        "rejection_rate": round(1 - len(ontology) / len(candidates), 2) if candidates else 0,
        "by_strand": {},
        "by_promotion_reason": {},
        "confidence_distribution": {
            "high (>=0.8)": sum(1 for t in ontology if t["confidence"] >= 0.8),
            "medium (0.6-0.8)": sum(1 for t in ontology if 0.6 <= t["confidence"] < 0.8),
            "low (<0.6)": sum(1 for t in ontology if t["confidence"] < 0.6),
        }
    }

    for term in ontology:
        strand = term["strand"]  # Guaranteed non-None
        stats["by_strand"][strand] = stats["by_strand"].get(strand, 0) + 1

        reason = term["promotion_reason"]
        stats["by_promotion_reason"][reason] = stats["by_promotion_reason"].get(reason, 0) + 1

    # Verify no Unknown strand (sanity check)
    assert "Unknown" not in stats["by_strand"], "BUG: Found Unknown strand in promoted terms"

    logger.log("statistics", **stats)

    # Prepare output
    output = {
        "metadata": {
            "phase": 4,
            "source": input_path,
            "config_hash": config_hash,
            "freeze_timestamp": datetime.now().isoformat(),
            "statistics": stats,
            "promotion_rules": {
                "rule_1": "Appears in reference/overview sections with evidence >= 2",
                "rule_2": "Appears in >= 2 units AND in instructional sections",
                "strand_requirement": "Strand must be deterministically inferred (no None allowed)"
            }
        },
        "ontology": ontology
    }

    # Write output
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    logger.log("output_written", path=output_path)
    logger.log("phase_complete")

    return ontology


def print_sample_output(ontology: list[dict], num_terms: int = 30):
    """Print sample output for verification."""
    print("\n" + "="*70)
    print("PHASE 4 ONTOLOGY - PROMOTED INDEX TERMS")
    print("="*70)

    for i, term in enumerate(ontology[:num_terms], 1):
        print(f"\n{i}. {term['display']} (ID: {term['id']})")
        print(f"   Strand: {term['strand']}")
        print(f"   Confidence: {term['confidence']}")
        print(f"   Evidence: {term['evidence_count']} | Units: {term['units']}")
        print(f"   Reason: {term['promotion_reason']}")
        if term['aliases']:
            print(f"   Aliases: {term['aliases']}")

    print("\n" + "="*70)

    # Summary statistics
    print(f"Total promoted terms: {len(ontology)}")

    strands = {}
    for t in ontology:
        s = t["strand"]
        strands[s] = strands.get(s, 0) + 1
    print(f"By strand: {strands}")

    reasons = {}
    for t in ontology:
        r = t["promotion_reason"]
        reasons[r] = reasons.get(r, 0) + 1
    print(f"By promotion reason: {reasons}")

    print("="*70)


if __name__ == "__main__":
    ontology = run_phase_4()
    print_sample_output(ontology)
