"""Phase 3 Step 1: Page-bounded, line-aware chunking of all 13 KSCST SPP PDFs into chunks.jsonl."""
import json
import re
from pathlib import Path
import pymupdf

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_PATH = ROOT / "data" / "processed" / "chunks.jsonl"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 120

SERIES_MAP = {
    "SPP_40_series_sponsored_BE_MTech_projects_collegewise.pdf": ("40S", "2016-17"),
    "SPP_41_series_sponsored_BE_MTech_projects_collegewise.pdf": ("41S", "2017-18"),
    "41S_SPP_Projects_Further_Development.pdf": ("41S", "2017-18"),
    "42S_SPP_Approved_List_StreamA.pdf": ("42S", "2018-19"),
    "42S_SPP_Approved_List_StreamB.pdf": ("42S", "2018-19"),
    "42S_SPP_Approved_List_StreamC.pdf": ("42S", "2018-19"),
    "43S_SPP_collegewise_status_projects_details_release_of_sanctiond_amount_after_evaluation.pdf": ("43S", "2019-20"),
    "44S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf": ("44S", "2020-21"),
    "45S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf": ("45S", "2021-22"),
    "46S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf": ("46S", "2022-23"),
    "08_47S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf": ("47S", "2023-24"),
    "08_48S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf": ("48S", "2024-25"),
    "03_49S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf": ("49S", "2025-26"),
}


def redact_sensitive(text: str) -> str:
    text = re.sub(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", "[IFSC_REDACTED]", text)
    text = re.sub(r"\b\d{10,18}\b", "[ACCT_REDACTED]", text)
    return text


def split_page_lines(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    """Split a single page's text on line boundaries with character overlap."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []

    chunks = []
    current = ""
    for line in lines:
        candidate = f"{current}\n{line}".strip() if current else line
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
                tail = current[-overlap:].strip() if overlap > 0 else ""
                current = f"{tail}\n{line}".strip() if tail else line
            else:
                # Single very long line: hard-split cleanly
                for i in range(0, len(line), chunk_size - overlap):
                    chunks.append(line[i : i + chunk_size])
                current = ""
    if current:
        chunks.append(current)
    return chunks


def build_chunks():
    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        pdf_files = sorted((DATA_DIR / "kscst_spp_pdfs").glob("*.pdf"))

    total_chunks = 0
    total_pages = 0

    with OUT_PATH.open("w", encoding="utf-8") as f:
        for pdf_path in pdf_files:
            fname = pdf_path.name
            series, acad_year = SERIES_MAP.get(fname, ("UNKNOWN", "UNKNOWN"))
            doc = pymupdf.open(pdf_path)
            for idx in range(len(doc)):
                page_num = idx + 1
                total_pages += 1
                raw_text = redact_sensitive(doc[idx].get_text("text") or "")
                page_chunks = split_page_lines(raw_text)
                for c_idx, chunk_text in enumerate(page_chunks):
                    record = {
                        "id": f"{series}_{pdf_path.stem[:12]}_p{page_num}_c{c_idx}",
                        "text": chunk_text,
                        "metadata": {
                            "source_pdf": fname,
                            "spp_series": series,
                            "academic_year": acad_year,
                            "page_number": page_num,
                            "chunk_index": c_idx,
                            "has_neft_mention": bool(re.search(r"\bNEFT\b", chunk_text, re.I)),
                            "has_uc_mention": bool(re.search(r"\bUC\b|Utilization Certificate", chunk_text, re.I)),
                            "has_amount_mention": bool(re.search(r"Rs\.?|₹|Sanctioned|Released", chunk_text, re.I)),
                        },
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                    total_chunks += 1
            doc.close()

    print(f"Chunking complete: {len(pdf_files)} PDFs, {total_pages} pages -> {total_chunks} chunks")
    print(f"Saved to: {OUT_PATH}")


if __name__ == "__main__":
    build_chunks()
