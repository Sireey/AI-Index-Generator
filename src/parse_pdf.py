"""
Phase 1: Document Ingestion & Location-Safe Text Extraction

This module extracts clean text from PDF files while preserving page numbers
and structural hints. It removes headers, footers, and embedded page numbers.

Page numbering strategy:
1. Detect printed page numbers as anchors
2. Interpolate between anchors, skipping blank pages in the count
3. Blank pages don't increment book page numbers

Output: outputs/phase_1_pages.json
"""

import json
import re
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
import yaml


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_config_hash(config: dict) -> str:
    """Generate hash of config for determinism tracking."""
    config_str = json.dumps(config, sort_keys=True)
    return hashlib.md5(config_str.encode()).hexdigest()[:8]


class Phase1Logger:
    """JSONL logger for Phase 1 operations."""
    
    def __init__(self, log_path: str = "logs/phase_1.log"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.write_text("")
    
    def log(self, event: str, **kwargs):
        """Write a log entry."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "phase": 1,
            "event": event,
            **kwargs
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


def is_header_or_footer(block: dict, page_height: float, config: dict) -> bool:
    """Determine if a text block is a header or footer based on position."""
    bbox = block.get("bbox", (0, 0, 0, 0))
    y_top = bbox[1]
    y_bottom = bbox[3]
    
    header_max_y = config.get("phase_1", {}).get("header_max_y", 50)
    footer_min_y_ratio = config.get("phase_1", {}).get("footer_min_y_ratio", 0.92)
    
    if y_top < header_max_y:
        return True
    
    footer_min_y = page_height * footer_min_y_ratio
    if y_bottom > footer_min_y:
        return True
    
    return False


def extract_printed_page_number(page: fitz.Page, config: dict) -> Optional[int]:
    """
    Extract printed page number from header/footer regions.
    Returns the number if found, None otherwise.
    """
    page_height = page.rect.height
    
    header_max_y = config.get("phase_1", {}).get("header_max_y", 50)
    footer_min_y_ratio = config.get("phase_1", {}).get("footer_min_y_ratio", 0.92)
    footer_min_y = page_height * footer_min_y_ratio
    
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
    
    candidates = []
    
    for block in blocks:
        if block.get("type") != 0:
            continue
        
        bbox = block.get("bbox", (0, 0, 0, 0))
        y_top = bbox[1]
        y_bottom = bbox[3]
        
        is_header = y_top < header_max_y
        is_footer = y_bottom > footer_min_y
        
        if not (is_header or is_footer):
            continue
        
        block_text = ""
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                block_text += span.get("text", "")
        
        block_text = block_text.strip()
        
        # Standalone number
        if re.match(r'^\s*(\d{1,4})\s*$', block_text):
            num = int(re.search(r'\d+', block_text).group())
            if 1 <= num <= 9999:
                candidates.append({"number": num, "region": "footer" if is_footer else "header"})
        
        # "Page X" pattern
        match = re.search(r'\bPage\s+(\d{1,4})\b', block_text, re.IGNORECASE)
        if match:
            num = int(match.group(1))
            if 1 <= num <= 9999:
                candidates.append({"number": num, "region": "footer" if is_footer else "header"})
    
    if not candidates:
        return None
    
    # Prefer footer numbers
    footer_nums = [c for c in candidates if c["region"] == "footer"]
    if footer_nums:
        return footer_nums[0]["number"]
    
    return candidates[0]["number"]


def remove_page_number_patterns(text: str) -> str:
    """Remove embedded page number patterns from text."""
    text = re.sub(r'\bPage\s+\d+(\s+of\s+\d+)?\b', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*[-–—]\s*\d+\s*[-–—]\s*', ' ', text)
    text = re.sub(r'^\s*\d{1,4}\s*$', '', text, flags=re.MULTILINE)
    return text.strip()


def clean_text(text: str, config: dict) -> str:
    """Clean extracted text by removing artifacts and normalizing whitespace."""
    if not text:
        return ""
    
    text = remove_page_number_patterns(text)
    text = re.sub(r'\s+', ' ', text)
    text = text.strip()
    
    return text


def extract_page_text_raw(page: fitz.Page, config: dict) -> Optional[str]:
    """Extract clean text from a single PDF page (without logging)."""
    page_height = page.rect.height
    
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
    
    text_parts = []
    
    for block in blocks:
        if block.get("type") != 0:
            continue
        
        if is_header_or_footer(block, page_height, config):
            continue
        
        block_text = ""
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                block_text += span.get("text", "")
            block_text += "\n"
        
        if block_text.strip():
            text_parts.append(block_text.strip())
    
    raw_text = "\n".join(text_parts)
    cleaned_text = clean_text(raw_text, config)
    
    min_length = config.get("phase_1", {}).get("min_text_length", 10)
    if len(cleaned_text) < min_length:
        return None
    
    return cleaned_text


def extract_pdf(pdf_path: str, config: dict, logger: Phase1Logger) -> list[dict]:
    """
    Extract text from all pages of a PDF with correct page numbering.
    
    Strategy:
    1. First pass: identify anchors (printed page numbers) and content pages
    2. Second pass: assign book page numbers, skipping blank pages in count
    """
    logger.log("extraction_start", pdf_path=pdf_path)
    
    doc = fitz.open(pdf_path)
    total_pdf_pages = len(doc)
    
    # First pass: gather info about each page
    page_info = []  # List of {pdf_page, has_content, printed_number, text}
    
    for page in doc:
        pdf_page = page.number + 1
        text = extract_page_text_raw(page, config)
        printed_num = extract_printed_page_number(page, config)
        
        page_info.append({
            "pdf_page": pdf_page,
            "has_content": text is not None,
            "printed_number": printed_num,
            "text": text
        })
        
        if printed_num is not None:
            logger.log("anchor_found", pdf_page=pdf_page, printed_page=printed_num)
    
    doc.close()
    
    # Find anchors
    anchors = [(p["pdf_page"], p["printed_number"]) 
               for p in page_info if p["printed_number"] is not None]
    
    logger.log("anchors_summary", total_anchors=len(anchors))
    
    # Second pass: assign book page numbers
    # Strategy: use anchors to establish mapping, interpolate for others
    
    pages = []
    
    if not anchors:
        # No anchors - use config offset
        offset = config.get("phase_1", {}).get("page_offset", 0)
        logger.log("no_anchors_using_offset", offset=offset)
        
        content_page_count = 0
        for info in page_info:
            if info["has_content"]:
                content_page_count += 1
                book_page = content_page_count + offset
                if book_page >= 1:
                    pages.append({
                        "page": book_page,
                        "pdf_page": info["pdf_page"],
                        "text": info["text"]
                    })
    else:
        # Use anchor-based assignment
        # Sort anchors
        anchors_sorted = sorted(anchors)
        
        # For each content page, find its book page number
        # by counting content pages from the nearest previous anchor
        
        for i, info in enumerate(page_info):
            if not info["has_content"]:
                logger.log("page_skipped", pdf_page=info["pdf_page"], reason="no_content")
                continue
            
            pdf_page = info["pdf_page"]
            
            # If this page has a printed number, use it
            if info["printed_number"] is not None:
                book_page = info["printed_number"]
            else:
                # Find the nearest previous anchor
                prev_anchor = None
                for ap, bp in anchors_sorted:
                    if ap <= pdf_page:
                        prev_anchor = (ap, bp)
                    else:
                        break
                
                if prev_anchor:
                    anchor_pdf, anchor_book = prev_anchor
                    
                    # Count content pages between anchor and current page
                    content_pages_between = 0
                    for j in range(i):
                        if page_info[j]["pdf_page"] > anchor_pdf and page_info[j]["pdf_page"] < pdf_page:
                            if page_info[j]["has_content"]:
                                content_pages_between += 1
                    
                    book_page = anchor_book + content_pages_between + 1
                else:
                    # No previous anchor - find next anchor and count backwards
                    next_anchor = None
                    for ap, bp in anchors_sorted:
                        if ap > pdf_page:
                            next_anchor = (ap, bp)
                            break
                    
                    if next_anchor:
                        anchor_pdf, anchor_book = next_anchor
                        
                        # Count content pages between current and anchor
                        content_pages_between = 0
                        for j, pinfo in enumerate(page_info):
                            if pinfo["pdf_page"] > pdf_page and pinfo["pdf_page"] < anchor_pdf:
                                if pinfo["has_content"]:
                                    content_pages_between += 1
                        
                        book_page = anchor_book - content_pages_between - 1
                    else:
                        # Shouldn't happen
                        book_page = pdf_page
            
            if book_page >= 1:
                pages.append({
                    "page": book_page,
                    "pdf_page": pdf_page,
                    "text": info["text"]
                })
                logger.log("page_extracted", pdf_page=pdf_page, book_page=book_page)
    
    logger.log("extraction_complete", total_pages=len(pages))
    
    return pages


def run_phase_1(pdf_path: str, output_path: str = "outputs/phase_1_pages.json",
                config_path: str = "config.yaml") -> list[dict]:
    """Execute Phase 1: Document Ingestion & Text Extraction."""
    config = load_config(config_path)
    config_hash = get_config_hash(config)
    
    logger = Phase1Logger()
    logger.log("phase_start", config_hash=config_hash, 
               random_seed=config.get("determinism", {}).get("random_seed", 42))
    
    pages = extract_pdf(pdf_path, config, logger)
    
    output = {
        "metadata": {
            "phase": 1,
            "source_pdf": pdf_path,
            "config_hash": config_hash,
            "extraction_timestamp": datetime.now().isoformat(),
            "total_pages_extracted": len(pages),
            "page_numbering": "anchor-based with blank page skipping"
        },
        "pages": pages
    }
    
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    logger.log("output_written", path=output_path, page_count=len(pages))
    logger.log("phase_complete")
    
    return pages


def print_sample_output(pages: list[dict], num_pages: int = 10):
    """Print sample output for verification."""
    print("\n" + "="*60)
    print("PHASE 1 SAMPLE OUTPUT")
    print("="*60)
    
    for page_data in pages[:num_pages]:
        book_page = page_data['page']
        pdf_page = page_data['pdf_page']
        print(f"\n--- Page {book_page} (PDF page {pdf_page}) ---")
        text = page_data['text']
        if len(text) > 300:
            print(text[:300] + "...")
        else:
            print(text)
    
    print("\n" + "="*60)
    print(f"Total pages extracted: {len(pages)}")
    if pages:
        print(f"Page range: {pages[0]['page']} to {pages[-1]['page']}")
    
    # Check for duplicates or gaps
    page_nums = [p['page'] for p in pages]
    duplicates = [p for p in page_nums if page_nums.count(p) > 1]
    if duplicates:
        print(f"WARNING: Duplicate page numbers: {set(duplicates)}")
    
    print("="*60)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
    else:
        data_dir = Path("data")
        pdfs = list(data_dir.glob("*.pdf"))
        if not pdfs:
            print("ERROR: No PDF files found in data/ directory")
            sys.exit(1)
        pdf_path = str(pdfs[0])
        print(f"Using PDF: {pdf_path}")
    
    pages = run_phase_1(pdf_path)
    print_sample_output(pages)
