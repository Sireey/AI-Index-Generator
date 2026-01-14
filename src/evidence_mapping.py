"""
Phase 5: Evidence Mapping (RAG + LLM validation)

For each frozen ontology concept, find (unit, page) locations where the concept
is actually taught. Retrieval uses embeddings over Phase 2 enriched pages and
is constrained by strand, unit overlap, and allowed section types. A GPT-4
binary gate filters candidates to true teaching evidence.

Inputs (read-only):
- outputs/phase_2_enriched.json
- outputs/phase_4_ontology.json
- outputs/phase_1_pages.json

Outputs:
- outputs/phase_5_evidence.json
- logs/phase_5.log (JSONL)
"""

import hashlib
import json
import random
import re
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple

import yaml
from openai import OpenAI


ALLOWED_SECTION_TYPES = {
    "primary_instruction",
    "guided_practice",
    "independent_practice",
    "objective",
}

DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"
DEFAULT_LLM_MODEL = "gpt-4o-mini"


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_config_hash(config: dict) -> str:
    """Generate hash of config for determinism tracking."""
    config_str = json.dumps(config, sort_keys=True)
    return hashlib.md5(config_str.encode()).hexdigest()[:8]


def set_determinism(seed: int) -> None:
    """Set random seeds for deterministic behavior."""
    random.seed(seed)


class Phase5Logger:
    """JSONL logger for Phase 5 operations."""

    def __init__(self, log_path: str = "logs/phase_5.log"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        # Reset log each run for clarity
        self.log_path.write_text("")

    def log(self, event: str, **kwargs) -> None:
        """Write a log entry."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "phase": 5,
            "event": event,
            **kwargs,
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


class HashEmbeddingFunction:
    """
    Deterministic hashing-based embedding function.

    This avoids external calls during testing while still producing
    vector representations suitable for similarity search.
    """

    def __init__(self, dimensions: int = 128):
        self.dimensions = dimensions

    def __call__(self, texts: Sequence[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for text in texts:
            vec = [0.0] * self.dimensions
            tokens = re.findall(r"[a-z]+", text.lower())
            for token in tokens:
                token_hash = int(hashlib.md5(token.encode()).hexdigest(), 16)
                vec[token_hash % self.dimensions] += 1.0
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class EvidenceMapper:
    """Main driver for Phase 5 evidence mapping."""

    def __init__(
        self,
        config_path: str = "config.yaml",
        top_k: int = 5,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
        llm_model: str = DEFAULT_LLM_MODEL,
        embedding_function: Optional[Callable[[Sequence[str]], List[List[float]]]] = None,
        llm_checker: Optional[Callable[[str, str], str]] = None,
        log_path: str = "logs/phase_5.log",
    ):
        self.config = load_config(config_path)
        self.config_hash = get_config_hash(self.config)
        self.random_seed = self.config.get("determinism", {}).get("random_seed", 42)
        set_determinism(self.random_seed)

        self.top_k = top_k
        self.embedding_model = embedding_model
        self.llm_model = llm_model
        self.embedding_function = embedding_function
        self.llm_checker = llm_checker
        self.logger = Phase5Logger(log_path=log_path)

        self.phase1_pages = self._load_json("outputs/phase_1_pages.json")["pages"]
        self.phase2_data = self._load_json("outputs/phase_2_enriched.json")
        self.ontology = self._load_json("outputs/phase_4_ontology.json")["ontology"]

        self.valid_pages = {p["page"] for p in self.phase1_pages}
        self.allowed_pages = self._filter_allowed_pages(self.phase2_data["pages"])

        self.embedding_fn = self._resolve_embedding_function()
        self.index = self._build_index()
        self.llm_client = None if self.llm_checker else OpenAI()

    def _load_json(self, path: str) -> dict:
        """Load a JSON file."""
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _filter_allowed_pages(self, pages: List[dict]) -> List[dict]:
        """Filter pages to those eligible for evidence search."""
        filtered: List[dict] = []
        for page in pages:
            if page.get("section_type") not in ALLOWED_SECTION_TYPES:
                continue
            if page.get("unit") is None:
                # Cannot map evidence without unit context
                continue
            if page.get("page") not in self.valid_pages:
                continue
            filtered.append(page)
        # Stable ordering for determinism
        return sorted(filtered, key=lambda p: (p.get("unit") or 0, p.get("page") or 0))

    def _resolve_embedding_function(self) -> Callable[[Sequence[str]], List[List[float]]]:
        """Select embedding function, defaulting to OpenAI embeddings."""
        if self.embedding_function:
            return self.embedding_function
        openai_client = OpenAI()

        def openai_embedder(texts: Sequence[str]) -> List[List[float]]:
            response = openai_client.embeddings.create(
                input=list(texts),
                model=self.embedding_model,
            )
            return [item.embedding for item in response.data]

        return openai_embedder

    def _build_index(self) -> List[dict]:
        """Build an in-memory embedding index for allowed pages."""
        documents = [page.get("text", "") for page in self.allowed_pages]
        embeddings = self.embedding_fn(documents)

        index: List[dict] = []
        for page, embedding in zip(self.allowed_pages, embeddings):
            index.append(
                {
                    "page": page.get("page"),
                    "unit": page.get("unit"),
                    "strand": page.get("strand"),
                    "section_type": page.get("section_type"),
                    "text": page.get("text", ""),
                    "embedding": embedding,
                }
            )

        self.logger.log(
            event="index_built",
            documents=len(index),
            allowed_section_types=sorted(ALLOWED_SECTION_TYPES),
        )
        return index

    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        """Compute cosine similarity between two vectors."""
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5 or 1.0
        norm_b = sum(y * y for y in b) ** 0.5 or 1.0
        return dot / (norm_a * norm_b)

    def _query_candidates(self, concept: dict) -> List[dict]:
        """Retrieve candidate passages for a concept with constraints."""
        concept_units = concept.get("units", [])

        query_embedding = self.embedding_fn(
            [concept.get("display", concept["id"])]
        )[0]

        concept_strand = concept.get("strand")
        candidates: List[dict] = []
        for entry in self.index:
            if entry.get("unit") not in concept_units:
                continue
            if concept_strand and entry.get("strand") not in (concept_strand, None):
                continue
            similarity = self._cosine_similarity(query_embedding, entry["embedding"])
            candidates.append(
                {
                    "page": entry.get("page"),
                    "unit": entry.get("unit"),
                    "strand": entry.get("strand"),
                    "section_type": entry.get("section_type"),
                    "text": entry.get("text"),
                    "distance": 1 - similarity,  # smaller is closer for consistency
                    "score": similarity,
                }
            )

        # Order by similarity descending, then page/unit for deterministic tie-breaking
        candidates = sorted(
            candidates,
            key=lambda c: (-c["score"], c["unit"], c["page"]),
        )[: self.top_k]

        self.logger.log(
            event="candidates_retrieved",
            concept_id=concept["id"],
            candidate_count=len(candidates),
        )
        return candidates

    def _normalize_llm_response(self, content: str) -> str:
        """Normalize LLM output to strict YES/NO."""
        normalized = content.strip().upper()
        if normalized.startswith("YES"):
            return "YES"
        if normalized.startswith("NO"):
            return "NO"
        return "NO"

    def llm_yes_no(self, concept_display: str, passage: str) -> Tuple[str, str]:
        """
        Ask GPT-4 to determine if passage teaches the concept.

        Returns (normalized_response, raw_response_text).
        """
        if self.llm_checker:
            raw_response = self.llm_checker(concept_display, passage)
            normalized = self._normalize_llm_response(raw_response)
            return normalized, raw_response

        prompt = (
            "You are an expert literacy curriculum analyst. "
            "Answer YES or NO only.\n\n"
            f"Concept: {concept_display}\n\n"
            f"Passage:\n{passage}\n\n"
            "Does this passage teach or practice the concept above? Respond with YES or NO only."
        )
        response = self.llm_client.chat.completions.create(
            model=self.llm_model,
            temperature=0,
            max_tokens=5,
            seed=self.random_seed,
            messages=[
                {"role": "system", "content": "Answer strictly with YES or NO."},
                {"role": "user", "content": prompt},
            ],
        )
        raw_response = response.choices[0].message.content.strip()
        normalized = self._normalize_llm_response(raw_response)
        return normalized, raw_response

    def map_concept(self, concept: dict) -> dict:
        """Map a single concept to evidence locations."""
        candidates = self._query_candidates(concept)
        locations: List[dict] = []
        seen_pairs = set()

        for candidate in candidates:
            location_key = (candidate.get("unit"), candidate.get("page"))
            if location_key in seen_pairs:
                continue

            normalized, raw_response = self.llm_yes_no(concept["display"], candidate["text"])
            self.logger.log(
                event="llm_response",
                concept_id=concept["id"],
                unit=candidate.get("unit"),
                page=candidate.get("page"),
                response=normalized,
                raw_response=raw_response,
                section_type=candidate.get("section_type"),
                distance=candidate.get("distance"),
            )

            if normalized != "YES":
                continue

            seen_pairs.add(location_key)
            locations.append(
                {
                    "unit": candidate.get("unit"),
                    "page": candidate.get("page"),
                }
            )

        entry = {"concept_id": concept["id"], "locations": locations}
        if not locations:
            entry["status"] = "no_evidence_found"
        return entry

    def run(self) -> List[dict]:
        """Run evidence mapping for all ontology concepts."""
        results: List[dict] = []
        sorted_ontology = sorted(self.ontology, key=lambda c: c["id"])

        for concept in sorted_ontology:
            entry = self.map_concept(concept)
            results.append(entry)

        with_evidence = sum(1 for r in results if r["locations"])
        without_evidence = len(results) - with_evidence
        self.statistics = {
            "total_concepts": len(results),
            "with_evidence": with_evidence,
            "without_evidence": without_evidence,
        }

        self.logger.log(
            event="phase_complete",
            total_concepts=self.statistics["total_concepts"],
            with_evidence=self.statistics["with_evidence"],
            without_evidence=self.statistics["without_evidence"],
        )
        return results


def write_output(evidence: List[dict], config_hash: str, metadata: dict) -> None:
    """Persist Phase 5 evidence output."""
    output_path = Path("outputs/phase_5_evidence.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "metadata": {
            "phase": 5,
            "sources": [
                "outputs/phase_2_enriched.json",
                "outputs/phase_4_ontology.json",
            ],
            "config_hash": config_hash,
            "evidence_timestamp": datetime.now().isoformat(),
        },
        "evidence": evidence,
    }
    payload["metadata"].update(metadata)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def run_phase_5(
    top_k: int = 5,
    embedding_function: Optional[Callable[[Sequence[str]], List[List[float]]]] = None,
    llm_checker: Optional[Callable[[str, str], str]] = None,
) -> List[dict]:
    """Entry point for executing Phase 5."""
    mapper = EvidenceMapper(
        top_k=top_k,
        embedding_function=embedding_function,
        llm_checker=llm_checker,
    )
    evidence = mapper.run()

    metadata = {
        "retrieval": {
            "top_k": top_k,
            "allowed_section_types": sorted(ALLOWED_SECTION_TYPES),
            "embedding_model": mapper.embedding_model,
            "llm_model": mapper.llm_model,
        },
        "statistics": mapper.statistics,
    }
    write_output(evidence, mapper.config_hash, metadata)
    return evidence


if __name__ == "__main__":
    run_phase_5()
