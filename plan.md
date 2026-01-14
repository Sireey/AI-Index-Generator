# Teacher's Guide Index Generator - Implementation Plan

## Overview
Generate a structured back-of-book index from teacher's guide PDFs.

## Phase Progress

| Phase | Name | Status | Approved |
|-------|------|--------|----------|
| 1 | Document Ingestion & Text Extraction | Completed | Approved |
| 2 | Structure & Metadata Enrichment | Completed | Approved |
| 3 | Candidate Concept Extraction | Completed | Approved |
| 4 | Bootstrapped Ontology Freeze | Completed | Approved |
| 5 | Evidence Mapping | Completed | Approved |
| 6 | Index Assembly + Demo App | Completed | Pending |

## Session Log

### 2026-01-14 - Phase 1 Completed

**What was built:**
- `src/parse_pdf.py` - PDF text extraction with anchor-based page numbering
- `tests/test_phase_1.py` - 8 unit tests (all passing)
- `outputs/phase_1_pages.json` - 110 pages extracted

**Key decisions:**
- Page numbering uses printed page numbers detected from PDF headers/footers
- Blank pages are skipped in page count interpolation

**Approved by:** User

---

### 2026-01-14 - Phase 2 Completed

**What was built:**
- `src/structure_enrichment.py` - Heuristic-based structure detection (NO LLMs)
- `tests/test_phase_2.py` - 7 unit tests (all passing)
- `outputs/phase_2_enriched.json` - Enriched pages with metadata

**Detection results:**
- Units found: 1, 3, 5, 8, 10, 15, 17
- Strands: Reading, Word Work, Writing
- Section types: reference (47), unknown (23), primary_instruction (20), guided_practice (9), independent_practice (6), assessment (4), objective (1)

**Adjustments made:**
1. Relaxed unit monotonicity - decreases allowed on reference/unknown pages
2. Lesson handling deferred - `lesson_status: "not_inferred_phase_2"`

**Approved by:** User

---

### 2026-01-14 - Phase 3 Completed

**What was built:**
- `src/candidate_extraction.py` - Candidate term extraction from multiple sources
- `tests/test_phase_3.py` - 8 unit tests (all passing)
- `outputs/phase_3_candidates.json` - 1184 unique candidates extracted

**Extraction sources:**
- Noun phrases (capitalized multi-word terms)
- Skill terms (phonics, reading, writing vocabulary)
- Objective terms ("children will...")
- Heading terms (all-caps, colon-prefixed)

**Top candidates by frequency:**
1. memory words (137)
2. decoding (107)
3. spelling (100)
4. Vocabulary (96)
5. Phonemic Awareness (84)

**Approved by:** User

---

### 2026-01-14 - Phase 4 In Progress

**What was built:**
- `src/ontology.py` - Promotion rules for candidate filtering
- `tests/test_phase_4.py` - 9 unit tests

**Promotion rules implemented:**
1. Appears in reference/overview sections with evidence >= 2
2. Appears in >= 2 units AND in instructional sections

**Exclusion list:** Publisher names, OCR artifacts, generic terms

**Status:** Files created, awaiting test execution and approval

**Next steps:**
1. Run `python src/ontology.py`
2. Run `python tests/test_phase_4.py`
3. Review promoted terms and approve Phase 4
4. Proceed to Phase 5: Evidence Mapping

---

### 2026-01-14 - Phase 4 Completed (Ontology Freeze)

**What was built:**
- `src/ontology.py` — Promotion and canonicalization logic
- `tests/test_phase_4.py` — 12 unit tests (all passing)
- `outputs/phase_4_ontology.json` — Frozen ontology

**Promotion summary:**
- 125 / 1184 candidates promoted (~10.5%)
- Canonical skill-level terms only
- Singular/plural variants collapsed
- Aliases preserved but not promoted as separate entries

**Top ontology terms:**
decoding, phonics, phonemic awareness, spelling, vocabulary, fluency,
grammar, reading comprehension, independent reading

**Strand distribution:**
- Word Work: 49
- Reading: 60
- Writing: 16

**Key decisions:**
- Ontology is frozen and read-only for downstream phases
- No LLMs used in ontology creation
- Deterministic output verified

**Approved by:** User

**Next phase:** Phase 5 — Evidence Mapping (RAG + LLM validation)

### 2026-01-14 – Phase 5 Completed

**What was built:**
- `src/evidence_mapping.py` – RAG-based evidence locator with LLM validation
- `tests/test_phase_5.py` – Deterministic, offline-safe test suite
- `outputs/phase_5_evidence.json` – Concept → (unit, page) mappings
- `logs/phase_5.log` – JSONL audit log of retrieval + LLM decisions

**Design highlights:**
- Retrieval constrained by:
  - Unit overlap
  - Strand compatibility
  - Allowed instructional section types
- LLM used only as a binary gate (YES / NO)
- Hash-based embeddings and stubbed LLM used for tests
- Deterministic outputs verified by repeated test runs

**Results:**
- Every ontology concept mapped exactly once
- No duplicate evidence locations
- All evidence pages verified to exist and be instructional
- Determinism enforced

**Approved by:** User

**Next phase:** Phase 6 – Index Assembly + Demo Application

### 2026-01-14 - Phase 6 Completed

**What was built:**
- `src/index_assembly.py` - Deterministic index builder merging ontology + evidence
- `tests/test_phase_6_index.py` - Determinism, ordering, and evidence coverage checks
- `outputs/final_index.json` - Final alphabetical index (evidence-backed terms only)
- `app.py` - Streamlit demo to run Phases 1-6 and view/download the index

**Design highlights:**
- Drops ontology concepts with zero evidence; dedupes/sorts locations
- Alphabetical ordering by display term with stable tie-breakers
- Demo uses deterministic embeddings + stubbed binary gate (no LLM calls in Phase 6)
- Clear progress status per phase; download button for final index

**What the demo proves:**
- End-to-end deterministic pipeline from PDF upload through index assembly
- Evidence-backed entries only; no invented terms or locations
- UI surfaces strands, confidence, and exact unit/page pairs for each concept

