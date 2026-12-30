"""PDF extraction module for KSCST SPP PDFs (40th–49th Series, 2016–17 to 2025–26)."""
import re
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd
import pymupdf

SERIES_MAP: Dict[str, Tuple[str, str, str]] = {
    "SPP_40_series_sponsored_BE_MTech_projects_collegewise.pdf": ("40S", "2016-17", "BE/MTech"),
    "SPP_41_series_sponsored_BE_MTech_projects_collegewise.pdf": ("41S", "2017-18", "BE/MTech"),
    "41S_SPP_Projects_Further_Development.pdf": ("41S", "2017-18", "Further Development"),
    "42S_SPP_Approved_List_StreamA.pdf": ("42S", "2018-19", "Stream A"),
    "42S_SPP_Approved_List_StreamB.pdf": ("42S", "2018-19", "Stream B"),
    "42S_SPP_Approved_List_StreamC.pdf": ("42S", "2018-19", "Stream C"),
    "43S_SPP_collegewise_status_projects_details_release_of_sanctiond_amount_after_evaluation.pdf": ("43S", "2019-20", "Sanctioned & Release Status"),
    "44S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf": ("44S", "2020-21", "Sanctioned & UC Status"),
    "45S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf": ("45S", "2021-22", "Sanctioned & UC Status"),
    "46S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf": ("46S", "2022-23", "Sanctioned & UC Status"),
    "08_47S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf": ("47S", "2023-24", "Sanctioned, NEFT & UC Status"),
    "08_48S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf": ("48S", "2024-25", "Sanctioned, NEFT & UC Status"),
    "03_49S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf": ("49S", "2025-26", "Sanctioned, NEFT & UC Status"),
}

REF_PATTERN = re.compile(r"\b(\d{2}S_[A-Z0-9]+_[A-Z0-9]+)\b")
COLLEGE_HDR_PATTERN = re.compile(
    r"^\s*\d{1,3}[.)]\s+([A-Z][A-Z0-9\s.,&()'/-]{8,}(?:COLLEGE|INSTITUTE|UNIVERSITY|TECHNOLOGY|ENGINEERING|POLYTECHNIC|ACADEMY|VIDYAPEETHA|SCHOOL)[A-Z0-9\s.,&()'/-]*)$"
)
AMOUNT_PATTERN = re.compile(r"\b([1-9]\d{3,4}(?:\.\d{1,2})?)\b")
NEFT_REF_PATTERN = re.compile(r"\b(?:NEFT|UTR|CHQ|DD)[:\s#-]*([A-Z0-9]{8,22})\b", re.I)


def extract_raw_records(pdf_dir: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Extract raw project records and PDF inventory from all KSCST SPP PDFs."""
    pdf_files = sorted(pdf_dir.glob("*.pdf"))
    inventory_rows: List[dict] = []
    raw_rows: List[dict] = []

    for pdf_path in pdf_files:
        fname = pdf_path.name
        series, acad_year, stream = SERIES_MAP.get(fname, ("UNKNOWN", "UNKNOWN", "Unknown"))
        has_payment_history = series not in {"40S", "41S", "42S"}

        doc = pymupdf.open(pdf_path)
        num_pages = len(doc)
        current_college = "Not Available"
        refs_in_pdf = 0

        for page_idx in range(num_pages):
            page_num = page_idx + 1
            text = (doc[page_idx].get_text("text") or "").strip()
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            seen_on_page = set()

            for i, ln in enumerate(lines):
                m_col = COLLEGE_HDR_PATTERN.match(ln)
                if m_col and not REF_PATTERN.search(ln):
                    cand = re.sub(r"\s+", " ", m_col.group(1)).strip(" ,.-")
                    if len(cand) > 10:
                        current_college = cand[:150]

                m_ref = REF_PATTERN.search(ln)
                if not m_ref:
                    continue
                proj_ref = m_ref.group(1)
                if proj_ref in seen_on_page:
                    continue
                seen_on_page.add(proj_ref)
                refs_in_pdf += 1

                block_lines = []
                for j in range(i, min(len(lines), i + 15)):
                    if j > i and REF_PATTERN.search(lines[j]):
                        break
                    block_lines.append(lines[j])
                block_text = " ".join(block_lines)

                # Extract title (first non-ref line in block)
                title_cand = block_lines[1] if len(block_lines) > 1 else "Not Available"

                sanctioned_amt = None
                for m_amt in AMOUNT_PATTERN.finditer(block_text):
                    val = float(m_amt.group(1))
                    if 1000.0 <= val <= 50000.0 and val % 500 == 0:
                        sanctioned_amt = val
                        break

                neft_match = NEFT_REF_PATTERN.search(block_text)
                neft_ref = neft_match.group(1) if (neft_match and has_payment_history) else None

                raw_rows.append(
                    {
                        "spp_series": series,
                        "academic_year": acad_year,
                        "stream_category": stream,
                        "project_ref": proj_ref,
                        "project_title": title_cand[:180],
                        "raw_college_name": current_college,
                        "raw_block_text": block_text[:400],
                        "sanctioned_amount": sanctioned_amt,
                        "released_amount": None,  # Kept strictly separate; never assumed equal to sanctioned
                        "payment_date": None,
                        "neft_reference": neft_ref,
                        "payment_history_available": has_payment_history,
                        "source_pdf": fname,
                        "page_number": page_num,
                    }
                )

        doc.close()
        inventory_rows.append(
            {
                "source_pdf": fname,
                "spp_series": series,
                "academic_year": acad_year,
                "stream_category": stream,
                "total_pages": num_pages,
                "records_extracted": refs_in_pdf,
                "historical_payment_records_present": has_payment_history,
            }
        )

    return pd.DataFrame(raw_rows), pd.DataFrame(inventory_rows)
