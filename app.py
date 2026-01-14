import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from parse_pdf import run_phase_1  # noqa: E402
from structure_enrichment import run_phase_2  # noqa: E402
from candidate_extraction import run_phase_3  # noqa: E402
from ontology import run_phase_4  # noqa: E402
from evidence_mapping import HashEmbeddingFunction, run_phase_5  # noqa: E402
from index_assembly import run_phase_6_index  # noqa: E402


st.set_page_config(page_title="AI Index Generator", layout="wide")
st.title("AI Index Generator")
# Removed caption per request

# Apply print-style typography and single-column feel
st.markdown(
    """
    <style>
    body, .stApp {
        font-family: "Georgia", "Times New Roman", serif;
        line-height: 1.25;
        background: #000;
        color: #f5f5f5;
    }
    .page {
        background: #fdfbf7;
        color: #111;
        max-width: 900px;
        margin: 1.5rem auto;
        padding: 1.25rem 1.5rem;
        border: 1px solid #ccc;
        box-shadow: 0 10px 30px rgba(0,0,0,0.25);
    }
    .index-container {
        column-count: 2;
        column-gap: 2rem;
        white-space: pre-wrap;
    }
    .index-letter {
        font-weight: 700;
        font-size: 1.05rem;
        margin-top: 0.9rem;
        margin-bottom: 0.15rem;
        text-align: center;
        border-bottom: 1px solid #999;
        padding-bottom: 0.1rem;
    }
    .index-entry {
        margin-left: 0.25rem;
    }
    .index-subentry {
        margin-left: 1.25rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def save_uploaded_pdf(upload) -> Path:
    """Persist uploaded PDF to data directory."""
    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)
    target_path = data_dir / "uploaded_teacher_guide.pdf"
    target_path.write_bytes(upload.read())
    return target_path


def dummy_llm(concept: str, passage: str) -> str:
    """
    Deterministic stub for Phase 5 gate.
    Returns YES if the concept text appears in the passage, else NO.
    """
    return "YES" if concept.lower() in passage.lower() else "NO"


def display_index(index_path: Path):
    """Render the final index."""
    data = json.loads(index_path.read_text(encoding="utf-8"))
    index = data.get("index", [])

    st.subheader("Alphabetical Index")

    def format_locations(locations):
        return "; ".join(f"{loc['unit']}/{loc['page']}" for loc in locations)

    # Group entries by first letter for traditional layout
    grouped = {}
    for entry in index:
        letter = entry["term"][0].upper()
        grouped.setdefault(letter, []).append(entry)

    lines = []
    for letter in sorted(grouped.keys()):
        # Blank line before each letter block
        if lines:
            lines.append("")
        lines.append(f"{letter}")
        for entry in grouped[letter]:
            line = entry["term"]
            locations = entry.get("locations", [])
            location_text = format_locations(locations)
            if location_text:
                line = f"{line}, {location_text}"
            lines.append(f"{line}")

            see_ref = entry.get("see")
            if see_ref:
                lines.append(f"  See {see_ref}.")
            see_also = entry.get("see_also")
            if see_also:
                lines.append(f"  See also {see_also}.")

            for sub in entry.get("subentries", []):
                sub_line = sub.get("term", "")
                sub_locations = sub.get("locations", [])
                sub_loc_text = format_locations(sub_locations)
                if sub_loc_text:
                    sub_line = f"{sub_line}, {sub_loc_text}"
                lines.append(f"  {sub_line}")

    index_text = "\n".join(lines)
    st.markdown(f"<div class='page'><div class='index-container'>{index_text}</div></div>", unsafe_allow_html=True)

    st.download_button(
        label="Download final_index.json",
        data=index_path.read_bytes(),
        file_name="final_index.json",
        mime="application/json",
    )


def run_pipeline(uploaded_pdf: Path):
    """Run Phases 1-6 sequentially on the uploaded PDF."""
    status = st.status("Running pipeline...", expanded=True)
    try:
        status.write("Phase 1: PDF extraction")
        run_phase_1(str(uploaded_pdf))

        status.write("Phase 2: Structure & metadata enrichment")
        run_phase_2()

        status.write("Phase 3: Candidate extraction")
        run_phase_3()

        status.write("Phase 4: Ontology (frozen rules)")
        run_phase_4()

        status.write("Phase 5: Evidence mapping (deterministic, no LLM calls)")
        run_phase_5(
            embedding_function=HashEmbeddingFunction(),
            llm_checker=dummy_llm,
        )

        status.write("Phase 6: Index assembly")
        run_phase_6_index()

        status.update(label="Pipeline completed", state="complete", expanded=False)
        return True
    except Exception as e:
        status.update(label="Pipeline failed", state="error", expanded=True)
        status.write(f"Error: {e}")
        return False


upload = st.file_uploader("Upload a Teacher Guide PDF", type=["pdf"])
generate = st.button("Generate Index", type="primary")

if generate:
    if not upload:
        st.warning("Please upload a PDF before generating the index.")
    else:
        pdf_path = save_uploaded_pdf(upload)
        success = run_pipeline(pdf_path)
        if success:
            st.success("Index generated successfully.")
            display_index(Path("outputs/final_index.json"))
