"""Extract structured KSCST SPP records (college, district, department, project_ref, sanctioned_amount, source_pdf, page_number)."""
import re
from pathlib import Path
import sys
import pandas as pd
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.sanctioned_amounts import (
    extract_budget_recommended_tables,
    extract_sanctioned_tables,
    extract_single_project_summary_sanctions,
    merge_sanctioned_and_budget_records,
    merge_sanctioned_records,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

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

REF_PATTERN = re.compile(r"\b(\d{2}S_[A-Z0-9]+(?:_[A-Z0-9]+)+)\b")
COLLEGE_HDR_PATTERN = re.compile(
    r"^\s*\d{1,3}[.)]\s+([A-Z][A-Z0-9\s.,&()'/-]{6,}(?:COLLEGE|INSTITUTE|UNIVERSITY|TECHNOLOGY|ENGINEERING|POLYTECHNIC|ACADEMY|VIDYAPEETHA|SCHOOL|CENTRE|CENTER|CAMPUS)[A-Z0-9\s.,&()'/-]*)$"
)
AMOUNT_PATTERN = re.compile(r"\b([1-9]\d{3,4}(?:\.\d{1,2})?)\b")

DISTRICT_KEYWORDS = {
    "BENGALURU": "Bengaluru", "BANGALORE": "Bengaluru",
    "MYSURU": "Mysuru", "MYSORE": "Mysuru",
    "MANGALURU": "Dakshina Kannada", "MANGALORE": "Dakshina Kannada", "SULLIA": "Dakshina Kannada", "PUTTUR": "Dakshina Kannada", "MOODBIDRI": "Dakshina Kannada", "BANTWAL": "Dakshina Kannada", "UJJIRE": "Dakshina Kannada",
    "HUBBALLI": "Dharwad", "HUBLI": "Dharwad", "DHARWAD": "Dharwad", "VARUR": "Dharwad",
    "BELAGAVI": "Belagavi", "BELGAUM": "Belagavi", "NIPPANI": "Belagavi", "CHIKKODI": "Belagavi",
    "KALABURAGI": "Kalaburagi", "GULBARGA": "Kalaburagi",
    "TUMAKURU": "Tumakuru", "TUMKUR": "Tumakuru", "TIPTUR": "Tumakuru", "GUBBI": "Tumakuru",
    "SHIVAMOGGA": "Shivamogga", "SHIMOGA": "Shivamogga",
    "DAVANAGERE": "Davanagere", "DAVANGERE": "Davanagere",
    "BALLARI": "Ballari", "BELLARY": "Ballari",
    "MANDYA": "Mandya", "NAGAMANGALA": "Mandya",
    "HASSAN": "Hassan", "UDUPI": "Udupi", "MANIPAL": "Udupi", "NITTE": "Udupi", "BANTAKAL": "Udupi",
    "CHIKKAMAGALURU": "Chikkamagaluru", "CHIKMAGALUR": "Chikkamagaluru",
    "KOLAR": "Kolar", "BIDAR": "Bidar", "BHALKI": "Bidar",
    "RAICHUR": "Raichur", "VIJAYAPURA": "Vijayapura", "BIJAPUR": "Vijayapura",
    "BAGALKOT": "Bagalkot", "BAGALKOTE": "Bagalkot",
    "GADAG": "Gadag", "HAVERI": "Haveri", "KOPPAL": "Koppal",
    "CHITRADURGA": "Chitradurga", "RAMANAGARA": "Ramanagara",
    "CHIKKABALLAPURA": "Chikkaballapura", "CHIKBALLAPUR": "Chikkaballapura",
    "CHAMARAJANAGAR": "Chamarajanagar", "KODAGU": "Kodagu", "MADIKERI": "Kodagu",
    "KARWAR": "Uttara Kannada", "BHATKAL": "Uttara Kannada", "HALIYAL": "Uttara Kannada", "SIRSI": "Uttara Kannada",
    "YADGIR": "Yadgir", "HOSAPETE": "Vijayanagara",
}

DEPT_RULES = [
    ("CSE", ["COMPUTER SCIENCE", "CSE", "CS&E", "COMP. SCI"]),
    ("ECE", ["ELECTRONICS AND COMMUNICATION", "ELECTRONICS & COMMUNICATION", "ECE", "E&C"]),
    ("ME", ["MECHANICAL ENGINEERING", "MECHANICAL ENGG", "MECH"]),
    ("EEE", ["ELECTRICAL AND ELECTRONICS", "ELECTRICAL & ELECTRONICS", "EEE", "E&E"]),
    ("CIVIL", ["CIVIL ENGINEERING", "CIVIL ENGG"]),
    ("ISE", ["INFORMATION SCIENCE", "ISE", "I.S.E"]),
    ("AI/ML", ["ARTIFICIAL INTELLIGENCE", "MACHINE LEARNING", "DATA SCIENCE", "AI & ML", "AI&ML"]),
    ("BIOTECH", ["BIOTECHNOLOGY", "BIO-TECHNOLOGY", "BIO TECHNOLOGY"]),
    ("CHEM", ["CHEMICAL ENGINEERING"]),
    ("AERO", ["AERONAUTICAL", "AEROSPACE"]),
    ("MCA", ["MASTER OF COMPUTER APPLICATIONS", "MCA"]),
]


def infer_district(college_str: str) -> str:
    upper = college_str.upper()
    for kw, dist in DISTRICT_KEYWORDS.items():
        if kw in upper:
            return dist
    return "Other / Unmapped"


def infer_department(text: str) -> str:
    upper = text.upper()
    for code, keywords in DEPT_RULES:
        for kw in keywords:
            if kw in upper:
                return code
    return "Other"


def extract_all():
    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    if not pdf_files:
        pdf_files = sorted((DATA_DIR / "kscst_spp_pdfs").glob("*.pdf"))

    inventory_rows = []
    project_rows = []

    for pdf_path in pdf_files:
        fname = pdf_path.name
        series, acad_year = SERIES_MAP.get(fname, ("UNKNOWN", "UNKNOWN"))
        doc = pymupdf.open(pdf_path)
        num_pages = len(doc)
        text_pages = 0
        low_text_pages = 0
        refs_found_in_pdf = 0
        current_college = "Unmapped College"
        current_district = "Other / Unmapped"

        for page_idx in range(num_pages):
            page_num = page_idx + 1
            text = doc[page_idx].get_text("text") or ""
            stripped = text.strip()
            if len(stripped) >= 50:
                text_pages += 1
            else:
                low_text_pages += 1

            lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
            seen_on_page = set()

            for i, ln in enumerate(lines):
                # Check for college header
                m_col = COLLEGE_HDR_PATTERN.match(ln)
                if m_col and not REF_PATTERN.search(ln):
                    cand = re.sub(r"\s+", " ", m_col.group(1)).strip(" ,.-")
                    if len(cand) > 10:
                        current_college = cand[:140]
                        current_district = infer_district(current_college)

                m_ref = REF_PATTERN.search(ln)
                if not m_ref:
                    continue
                proj_ref = m_ref.group(1)
                if proj_ref in seen_on_page:
                    continue
                seen_on_page.add(proj_ref)
                refs_found_in_pdf += 1

                # Look ahead up to 14 lines (stopping if next project ref appears)
                block_lines = []
                for j in range(i, min(len(lines), i + 15)):
                    if j > i and REF_PATTERN.search(lines[j]):
                        break
                    block_lines.append(lines[j])
                block_text = " ".join(block_lines)

                dept = infer_department(block_text)

                # Extract sanctioned amount if a valid KSCST project amount (1000 - 50000) appears
                sanctioned_amt = None
                for m_amt in AMOUNT_PATTERN.finditer(block_text):
                    val = float(m_amt.group(1))
                    if 1000.0 <= val <= 50000.0 and val % 500 == 0:
                        sanctioned_amt = val
                        break

                context_clean = re.sub(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", "[IFSC_REDACTED]", block_text)
                context_clean = re.sub(r"\b\d{10,18}\b", "[ACCT_REDACTED]", context_clean)

                project_rows.append(
                    {
                        "spp_series": series,
                        "academic_year": acad_year,
                        "project_ref": proj_ref,
                        "college_name": current_college,
                        "district": current_district,
                        "department": dept,
                        "sanctioned_amount": sanctioned_amt,
                        "sanctioned_amount_source": "source PDF text" if sanctioned_amt is not None else None,
                        "released_amount": None,  # Kept strictly separate; never assumed equal to sanctioned
                        "source_pdf": fname,
                        "page_number": page_num,
                        "raw_context": context_clean[:350],
                        "needs_verification": sanctioned_amt is None,
                    }
                )

        doc.close()

        if series in {"40S", "45S", "46S", "47S", "48S", "49S"}:
            sanctioned_records = extract_sanctioned_tables(pdf_path)
            if series == "45S":
                sanctioned_records.extend(extract_single_project_summary_sanctions(pdf_path))
                budget_records = extract_budget_recommended_tables(pdf_path)
                table_records = merge_sanctioned_and_budget_records(
                    sanctioned_records, budget_records
                )
            else:
                table_records = list(merge_sanctioned_records(sanctioned_records).values())
            page_records = {}
            for record in table_records:
                page_ref = (record["page_number"], record["project_ref"])
                previous = page_records.get(page_ref)
                if previous is None or (
                    previous["sanctioned_amount"] is None
                    and record["sanctioned_amount"] is not None
                ):
                    page_records[page_ref] = record
            table_records = list(page_records.values())
            table_by_page = {}
            for record in table_records:
                table_by_page.setdefault(record["page_number"], []).append(record)

            source_rows = [
                row for row in project_rows if row["source_pdf"] == fname
            ]
            rows_by_page = {}
            for row in source_rows:
                row["sanctioned_amount"] = None
                row["sanctioned_amount_source"] = None
                row["sanctioned_page_number"] = None
                row["sanctioned_source_context"] = ""
                rows_by_page.setdefault(row["page_number"], []).append(row)

            for page_number, page_records in table_by_page.items():
                page_rows = rows_by_page.get(page_number, [])
                if len(page_rows) == len(page_records):
                    compatible = all(
                        row["project_ref"] == record["project_ref"]
                        or record["project_ref"].startswith(row["project_ref"])
                        or row["project_ref"].startswith(record["project_ref"])
                        for row, record in zip(page_rows, page_records)
                    )
                    if compatible:
                        for row, record in zip(page_rows, page_records):
                            row["project_ref"] = record["project_ref"]
                            row["sanctioned_amount"] = record["sanctioned_amount"]
                            row["sanctioned_amount_source"] = record.get(
                                "sanctioned_amount_source", "sanctioned amount"
                            )
                            row["sanctioned_page_number"] = record["page_number"]
                            row["sanctioned_source_context"] = record["raw_table_row"]
                        continue

                for record in page_records:
                    candidates = [
                        row for row in page_rows
                        if row["project_ref"] == record["project_ref"]
                    ]
                    if not candidates:
                        candidates = [
                            row for row in page_rows
                            if row["project_ref"].startswith(record["project_ref"])
                            or record["project_ref"].startswith(row["project_ref"])
                        ]
                    if len(candidates) == 1:
                        candidates[0]["project_ref"] = record["project_ref"]
                        candidates[0]["sanctioned_amount"] = record["sanctioned_amount"]
                        candidates[0]["sanctioned_amount_source"] = record.get(
                            "sanctioned_amount_source", "sanctioned amount"
                        )
                        candidates[0]["sanctioned_page_number"] = record["page_number"]
                        candidates[0]["sanctioned_source_context"] = record["raw_table_row"]

            for record in table_records:
                candidates = [
                    row for row in source_rows
                    if row["project_ref"] == record["project_ref"]
                ]
                if len(candidates) == 1:
                    candidates[0]["sanctioned_amount"] = record["sanctioned_amount"]
                    candidates[0]["sanctioned_amount_source"] = record.get(
                        "sanctioned_amount_source", "sanctioned amount"
                    )
                    candidates[0]["sanctioned_page_number"] = record["page_number"]
                    candidates[0]["sanctioned_source_context"] = record["raw_table_row"]
                    if record.get("college_name"):
                        candidates[0]["college_name"] = record["college_name"]
                        candidates[0]["district"] = infer_district(record["college_name"])

            for row in source_rows:
                row["needs_verification"] = row["sanctioned_amount"] is None

        inventory_rows.append(
            {
                "source_pdf": fname,
                "spp_series": series,
                "academic_year": acad_year,
                "size_bytes": pdf_path.stat().st_size,
                "size_mb": round(pdf_path.stat().st_size / (1024 * 1024), 2),
                "total_pages": num_pages,
                "digital_text_pages": text_pages,
                "low_text_pages": low_text_pages,
                "ocr_required": low_text_pages > 0,
                "project_refs_found": refs_found_in_pdf,
            }
        )
        print(f"Processed {fname} | {num_pages} pages | {refs_found_in_pdf} refs")

    inv_df = pd.DataFrame(inventory_rows)
    proj_df = pd.DataFrame(project_rows)
    if not proj_df.empty:
        proj_df["is_duplicate_ref_in_series"] = proj_df.duplicated(
            subset=["spp_series", "project_ref"], keep=False
        )

    inv_df.to_csv(OUT_DIR / "pdf_inventory.csv", index=False, encoding="utf-8")
    proj_df.to_csv(OUT_DIR / "projects_extracted.csv", index=False, encoding="utf-8")

    print("\n--- EXTRACTION SUMMARY ---")
    print(f"Total Project Refs: {len(proj_df)}")
    print(f"Sanctioned Amounts Parsed: {int(proj_df['sanctioned_amount'].notna().sum())}")
    print(f"Total Sanctioned (INR): {proj_df['sanctioned_amount'].sum():,.2f}")
    print(f"Unique Colleges: {proj_df['college_name'].nunique()}")
    print(f"Unique Districts: {proj_df['district'].nunique()}")


if __name__ == "__main__":
    extract_all()
