"""
Phase 6B: Teacher-Facing Lookup Expansion

Expand the final index with teacher-facing alias entries that redirect to
canonical ontology concepts. No new evidence or concepts are introduced.
Aliases carry no page numbers and serve as lookup redirects only.

Inputs (read-only):
- outputs/phase_3_candidates.json
- outputs/phase_4_ontology.json
- outputs/phase_5_evidence.json
- outputs/final_index.json   (from Phase 6A)

Output:
- outputs/final_index_expanded.json
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Set, Tuple

import yaml


def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_config_hash(config: dict) -> str:
    config_str = json.dumps(config, sort_keys=True)
    return hashlib.md5(config_str.encode()).hexdigest()[:8]


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def stringify_locations(locations: List[Dict[str, int]]) -> List[str]:
    """Convert list of {unit, page} dicts to ['unit/page'] strings."""
    out = []
    for loc in sorted({(l["unit"], l["page"]) for l in locations}, key=lambda l: (l[0], l[1])):
        out.append(f"{loc[0]}/{loc[1]}")
    return out


def stringify_locations_from_strings(locations: List[str]) -> List[str]:
    """Ensure deterministic ordering of stringified locations."""
    def key_fn(x: str):
        unit, page = x.split("/")
        return (int(unit), int(page))

    return sorted(set(locations), key=key_fn)


def normalize_tautology(term: str) -> str:
    """Collapse repeated word tautologies (e.g., 'Vocabulary Vocabulary')."""
    parts = term.strip().split()
    if len(parts) == 2 and parts[0].lower() == parts[1].lower():
        return parts[0]
    return term


def should_drop_alias(entry: dict) -> bool:
    """Drop aliases that reference themselves."""
    if entry.get("type") != "alias":
        return False
    term = entry.get("term", "").strip()
    see = entry.get("see", "").strip()
    return term.lower() == see.lower()


def clean_entries(entries: List[dict]) -> List[dict]:
    """Apply tautology collapse and drop self-referential aliases."""
    cleaned: List[dict] = []
    seen_terms: Set[str] = set()
    for e in entries:
        e = e.copy()
        e["term"] = normalize_tautology(e["term"])
        if should_drop_alias(e):
            continue
        if e.get("type") == "canonical":
            key = (e.get("term_id"), e.get("type"))
        else:
            key = (e["term"].lower(), e.get("type", ""))
        if key in seen_terms:
            continue
        seen_terms.add(key)
        # Ensure deterministic ordering of locations if present
        if e.get("locations"):
            e["locations"] = stringify_locations_from_strings(e["locations"])
        cleaned.append(e)
    cleaned.sort(key=lambda x: x["term"].lower())
    return cleaned


def build_candidate_lookup(candidates: List[dict]) -> Dict[str, Set[str]]:
    """Map normalized term -> set of surface candidate strings."""
    lookup: Dict[str, Set[str]] = {}
    for cand in candidates:
        norm = cand["normalized"]
        lookup.setdefault(norm, set()).add(cand["candidate_term"])
    return lookup


SECTION_LABELS = {
    "primary_instruction": "Instruction",
    "guided_practice": "Guided practice",
    "independent_practice": "Independent practice",
    "assessment": "Assessment",
}

# Map canonical section types to instructional roles we project
ROLE_SECTION_MAP: List[Tuple[str, str]] = [
    ("Instruction", "primary_instruction"),
    ("Guided practice", "guided_practice"),
    ("Independent practice", "independent_practice"),
    ("Assessment", "assessment"),
]

ACTION_VERBS = [
    "identify",
    "blend",
    "practice",
    "use",
    "read",
    "spell",
    "write",
    "decode",
    "segment",
    "count",
    "compare",
]

MATERIAL_KEYWORDS = [
    "book",
    "reader",
    "cards",
    "chart",
    "poster",
    "library",
    "skills",
    "word work",
    "spelling",
]


def friendly_lower(text: str) -> str:
    """Lowercase the text unless it is all-caps or title-case protected."""
    if text.isupper():
        return text
    return text.lower()


def collect_section_types_for_concept(locations: List[Dict[str, int]], page_index: Dict[int, List[str]]) -> Set[str]:
    """Find section types associated with the concept's evidence pages."""
    section_types: Set[str] = set()
    for loc in locations:
        for stype in page_index.get(loc["page"], []):
            section_types.add(stype)
    return section_types


def generate_aliases_for_concept(
    concept: dict,
    canonical_entry: dict,
    candidate_lookup: Dict[str, Set[str]],
    page_index: Dict[int, List[str]],
) -> List[dict]:
    """Create grounded, deterministic alias entries for a concept."""
    aliases: Set[str] = set()
    norm = concept["normalized"]
    display = canonical_entry["term"]

    # 1) Ontology aliases
    for alias in concept.get("aliases", []):
        if alias and alias.lower() != display.lower():
            aliases.add(alias)

    # 2) Surface variants from candidates
    for cand in candidate_lookup.get(norm, set()):
        if cand.lower() != display.lower():
            aliases.add(cand)

    # 3) Routine/context aliases from section types
    section_types = collect_section_types_for_concept(canonical_entry["locations_dict"], page_index)
    for stype in sorted(section_types):
        if stype in SECTION_LABELS:
            label = SECTION_LABELS[stype]
            aliases.add(f"{label}—{friendly_lower(display)}")

    # 4) Action-based aliases from candidate verbs
    for cand in sorted(candidate_lookup.get(norm, set())):
        parts = cand.split()
        if parts and parts[0].lower() in ACTION_VERBS:
            aliases.add(cand)

    # 5) Material-based aliases using keyword match
    for cand in sorted(candidate_lookup.get(norm, set())):
        cand_l = cand.lower()
        if any(kw in cand_l for kw in MATERIAL_KEYWORDS):
            aliases.add(cand)

    alias_entries = []
    for alias in sorted(aliases, key=lambda s: s.lower()):
        alias_entries.append(
            {
                "term": normalize_tautology(alias),
                "type": "alias",
                "see": normalize_tautology(display),
            }
        )
    return alias_entries


def generate_compound_entries(
    concept: dict,
    canonical_entry: dict,
    section_map: Dict[Tuple[int, int], Set[str]],
) -> List[dict]:
    """Create role-conditioned compound entries with page numbers."""
    entries: List[dict] = []
    display = canonical_entry["term"]
    locations = canonical_entry["locations_dict"]
    loc_by_tuple = {(loc["unit"], loc["page"]): f"{loc['unit']}/{loc['page']}" for loc in locations}

    for role_label, section_key in ROLE_SECTION_MAP:
        compound_term = normalize_tautology(f"{role_label}—{display}")
        projected = []
        for loc in locations:
            key = (loc["unit"], loc["page"])
            stypes = section_map.get(key, set())
            if section_key in stypes:
                projected.append(loc_by_tuple[key])
        projected = stringify_locations_from_strings(projected)
        if projected:
            entry = {
                "term": compound_term,
                "type": "compound",
                "concept": display,
                "locations": projected,
            }
        else:
            entry = {
                "term": compound_term,
                "type": "compound",
                "see": normalize_tautology(display),
                "concept": display,
                "locations": [],
            }
        entries.append(entry)

    return entries


def build_page_index(phase2_pages: List[dict]) -> Dict[int, List[str]]:
    """Map page -> list of section types (handles duplicates)."""
    idx: Dict[int, List[str]] = {}
    for p in phase2_pages:
        idx.setdefault(p["page"], []).append(p.get("section_type"))
    return idx


def expand_index() -> List[dict]:
    """Main expansion routine producing canonical + alias entries."""
    final_index = load_json("outputs/final_index.json")["index"]
    ontology = {t["id"]: t for t in load_json("outputs/phase_4_ontology.json")["ontology"]}
    candidates = load_json("outputs/phase_3_candidates.json")["candidates"]
    phase2_pages = load_json("outputs/phase_2_enriched.json")["pages"]

    candidate_lookup = build_candidate_lookup(candidates)
    page_index = build_page_index(phase2_pages)
    section_map_by_unit_page: Dict[Tuple[int, int], Set[str]] = {}
    for p in phase2_pages:
        key = (p.get("unit"), p.get("page"))
        section_map_by_unit_page.setdefault(key, set()).add(p.get("section_type"))

    entries: List[dict] = []
    alias_entries: List[dict] = []
    compound_entries: List[dict] = []

    for canonical in sorted(final_index, key=lambda c: c["term"].lower()):
        term_id = canonical["term_id"]
        concept = ontology[term_id]
        locations_dict = canonical["locations"]
        canonical_entry = {
            "term": normalize_tautology(canonical["term"]),
            "term_id": term_id,
            "type": "canonical",
            "locations": stringify_locations(locations_dict),
            "locations_dict": locations_dict,
        }
        entries.append(canonical_entry.copy())

        aliases = generate_aliases_for_concept(concept, canonical_entry, candidate_lookup, page_index)
        alias_entries.extend(aliases)

        compounds = generate_compound_entries(concept, canonical_entry, section_map_by_unit_page)
        compound_entries.extend(compounds)

    # Remove helper key
    for e in entries:
        e.pop("locations_dict", None)

    all_entries = entries + alias_entries + compound_entries
    all_entries = clean_entries(all_entries)
    return all_entries


def write_output(entries: List[dict], config_hash: str) -> None:
    output_path = Path("outputs/final_index_expanded.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "metadata": {
            "phase": "6B",
            "sources": [
                "outputs/final_index.json",
                "outputs/phase_3_candidates.json",
                "outputs/phase_4_ontology.json",
                "outputs/phase_2_enriched.json",
            ],
            "config_hash": config_hash,
            "generated_timestamp": datetime.now().isoformat(),
            "statistics": {
                "canonical_entries": sum(1 for e in entries if e["type"] == "canonical"),
                "alias_entries": sum(1 for e in entries if e["type"] == "alias"),
                "compound_entries": sum(1 for e in entries if e["type"] == "compound"),
                "total_entries": len(entries),
            },
        },
        "index": entries,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def run_phase_6b() -> List[dict]:
    config = load_config()
    config_hash = get_config_hash(config)
    entries = expand_index()
    write_output(entries, config_hash)
    return entries


if __name__ == "__main__":
    run_phase_6b()
