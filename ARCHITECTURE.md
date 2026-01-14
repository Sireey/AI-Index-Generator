# Architecture Document

## System Overview

This system generates curriculum-publisher-quality indexes from teacher's guide PDFs.

## Core Principles

1. **Structure first, semantics second** - Parse document structure before inferring meaning
2. **Ontology before generation** - Build concept taxonomy before generating index
3. **LLMs validate, not author** - LLMs only confirm/reject, never invent content
4. **Evidence traceability** - Every index entry links to source evidence
5. **Deterministic formatting** - Same input always produces same output

## Data Flow

PDF Input
↓
[Phase 1] Text Extraction (parse_pdf.py)
↓ outputs/phase_1_pages.json
[Phase 2] Structure Enrichment (structure_enrichment.py)
↓ outputs/phase_2_enriched.json
[Phase 3] Candidate Extraction (candidate_extraction.py)
↓ outputs/phase_3_candidates.json
[Phase 4] Ontology Freeze (ontology.py)
↓ outputs/phase_4_ontology.json
[Phase 5] Evidence Mapping (evidence_mapping.py)
↓ outputs/phase_5_evidence.json
[Phase 6] Index Assembly (index_assembly.py)
↓ outputs/phase_6_index.json
↓ outputs/phase_6_index.txt



## Module Responsibilities

### parse_pdf.py (Phase 1)
- Extract text page-by-page
- Preserve page numbers
- Remove headers/footers
- Output: Clean text with location data

### structure_enrichment.py (Phase 2)
- Infer unit boundaries
- Detect instructional strands
- Classify section types
- No LLM usage - heuristics only

### candidate_extraction.py (Phase 3)
- Extract potential index terms
- Source from headings, objectives, overviews
- Over-generate candidates
- Track evidence counts

### ontology.py (Phase 4)
- Promote candidates to index terms
- Apply promotion rules
- Freeze canonical forms
- Build alias mappings

### evidence_mapping.py (Phase 5)
- Map concepts to page locations
- Use embeddings for retrieval
- LLM validation (YES/NO only)
- No term invention allowed

### index_assembly.py (Phase 6)
- Alphabetical ordering
- Group subentries
- Merge page references
- Apply cross-reference rules
- Deterministic output

## LLM Constraints

LLMs may ONLY:
- Return YES/NO decisions
- Return confidence scores (0.0-1.0)

LLMs may NEVER:
- Invent new terms
- Rename concepts
- Format index entries
- Make editorial decisions
