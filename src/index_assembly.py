"""
Phase 6: Index Assembly

Build the final back-of-book index from the frozen ontology (Phase 4) and
evidence mappings (Phase 5). No LLMs are used in this phase.

Inputs (read-only):
- outputs/phase_4_ontology.json
- outputs/phase_5_evidence.json

Output:
- outputs/final_index.json
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import yaml


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_config_hash(config: dict) -> str:
    """Generate hash of config for determinism tracking."""
    config_str = json.dumps(config, sort_keys=True)
    return hashlib.md5(config_str.encode()).hexdigest()[:8]


def load_json(path: str) -> dict:
    """Load JSON content from disk."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def dedupe_and_sort_locations(locations: List[Dict]) -> List[Dict]:
    """Remove duplicate (unit, page) pairs and return sorted list."""
    seen = set()
    unique = []
    for loc in locations:
        key = (loc.get("unit"), loc.get("page"))
        if key in seen:
            continue
        seen.add(key)
        unique.append({"unit": loc.get("unit"), "page": loc.get("page")})
    unique.sort(key=lambda l: (l["unit"], l["page"]))
    return unique


def assemble_index(
    ontology_path: str = "outputs/phase_4_ontology.json",
    evidence_path: str = "outputs/phase_5_evidence.json",
) -> List[Dict]:
    """Merge ontology with evidence to produce final index entries."""
    ontology = load_json(ontology_path)["ontology"]
    evidence = load_json(evidence_path)["evidence"]

    evidence_by_id = {e["concept_id"]: e for e in evidence}
    entries: List[Dict] = []

    for term in ontology:
        ev = evidence_by_id.get(term["id"], {})
        locations = dedupe_and_sort_locations(ev.get("locations", []))
        if not locations:
            # Drop concepts with zero evidence
            continue
        entries.append(
            {
                "term": term["display"],
                "term_id": term["id"],
                "strand": term.get("strand"),
                "confidence": term.get("confidence"),
                "locations": locations,
            }
        )

    # Alphabetical order by display term (case-insensitive), stable tie-break on term_id
    entries.sort(key=lambda e: (e["term"].lower(), e["term_id"]))
    return entries


def write_output(entries: List[Dict], config_hash: str) -> None:
    """Persist final index to disk with metadata."""
    output_path = Path("outputs/final_index.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "metadata": {
            "phase": 6,
            "sources": [
                "outputs/phase_4_ontology.json",
                "outputs/phase_5_evidence.json",
            ],
            "config_hash": config_hash,
            "generated_timestamp": datetime.now().isoformat(),
            "statistics": {
                "total_concepts": len(load_json("outputs/phase_4_ontology.json")["ontology"]),
                "included_terms": len(entries),
                "dropped_no_evidence": len(load_json("outputs/phase_4_ontology.json")["ontology"]) - len(entries),
            },
        },
        "index": entries,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def run_phase_6_index() -> List[Dict]:
    """Entry point for Phase 6 index assembly."""
    config = load_config()
    config_hash = get_config_hash(config)
    entries = assemble_index()
    write_output(entries, config_hash)
    return entries


if __name__ == "__main__":
    run_phase_6_index()
