"""Step 2: Rebuild KSCST SPP extraction using pdfplumber tables + section-heading college detection."""
import re
from pathlib import Path
import pandas as pd
import pdfplumber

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

REF_RE = re.compile(r"\b(\d{2}S_[A-Z0-9]+_[A-Z0-9]+)\b")
COLLEGE_HDR_RE = re.compile(
    r"^\s*\d{1,3}[.)]\s+([A-Z][A-Z0-9\s.,&()'/-]{6,}(?:COLLEGE|INSTITUTE|UNIVERSITY|TECHNOLOGY|ENGINEERING|POLYTECHNIC|ACADEMY|VIDYAPEETHA|SCHOOL|CENTRE|CENTER)[A-Z0-9\s.,&()'/-]*)$"
)
AMT_RE = re.compile(r"^\s*(?:Rs\.?|₹|INR)?\s*([1-9]\d{3,4}(?:\.\d{1,2})?)\s*$", re.I)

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


def infer_district(college: str) -> str:
    u = college.upper()
    for kw, dist in DISTRICT_KEYWORDS.items():
        if kw in u:
            return dist
    return ""


def infer_dept(text: str) -> str:
    u = text.upper()
    for code, kws in DEPT_RULES:
        for kw in kws:
            if kw in u:
                return code
    return "Other"


def normalize_college(name: str) -> str:
    if not name:
        return ""
    s = re.sub(r"\s+", " ", name.upper()).strip(" ,.-")
    s = s.replace("MYSORE", "MYSURU").replace("BANGALORE", "BENGALURU").replace("&", "AND")
    return s


def extract_with_pdfplumber():
    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    rows = []
    inv_rows = []

    for pdf_path in pdf_files:
        fname = pdf_path.name
        series, acad_year = SERIES_MAP.get(fname, ("UNKNOWN", "UNKNOWN"))
        current_college = ""
        refs_count = 0

        with pdfplumber.open(pdf_path) as pdf:
            num_pages = len(pdf.pages)
            for p_idx, page in enumerate(pdf.pages):
                page_num = p_idx + 1
                text = page.extract_text() or ""
                for ln in text.splitlines():
                    m_col = COLLEGE_HDR_RE.match(ln.strip())
                    if m_col and not REF_RE.search(ln):
                        current_college = re.sub(r"\s+", " ", m_col.group(1)).strip(" ,.-")[:150]

                tables = page.extract_tables() or []
                seen_on_page = set()
                for tbl in tables:
                    for row in tbl:
                        if not row:
                            continue
                        cells = [re.sub(r"\s+", " ", str(c or "")).strip() for c in row]
                        joined = " | ".join(cells)
                        m_ref = REF_RE.search(joined)
                        if not m_ref:
                            continue
                        proj_ref = m_ref.group(1)
                        if proj_ref in seen_on_page:
                            continue
                        seen_on_page.add(proj_ref)
                        refs_count += 1

                        # Title is typically the cell right after project_ref
                        ref_idx = next((idx for idx, c in enumerate(cells) if proj_ref in c), 0)
                        title = cells[ref_idx + 1] if ref_idx + 1 < len(cells) else ""

                        # Sanctioned amount: look for clean numeric cell 1000..50000
                        sanctioned = None
                        for c in cells:
                            m_a = AMT_RE.match(c.replace(",", ""))
                            if m_a:
                                val = float(m_a.group(1))
                                if 1000.0 <= val <= 50000.0:
                                    sanctioned = val
                                    break

                        rows.append({
                            "spp_series": series,
                            "academic_year": acad_year,
                            "project_ref": proj_ref,
                            "title": title[:180],
                            "college_name": current_college or "Unmapped College",
                            "normalized_college": normalize_college(current_college) or "UNMAPPED COLLEGE",
                            "district": infer_district(current_college) or "Other / Unmapped",
                            "department": infer_dept(joined),
                            "sanctioned_amount": sanctioned,
                            "released_amount": None,
                            "source_pdf": fname,
                            "page_number": page_num,
                            "needs_verification": (not current_college) or (sanctioned is None),
                        })

        inv_rows.append({
            "source_pdf": fname,
            "spp_series": series,
            "academic_year": acad_year,
            "total_pages": num_pages,
            "project_refs_found": refs_count,
        })
        print(f"pdfplumber: {fname} | pages={num_pages} | refs={refs_count}")

    df = pd.DataFrame(rows)
    if not df.empty:
        df["is_duplicate_ref_in_series"] = df.duplicated(subset=["spp_series", "project_ref"], keep=False)

    df.to_csv(OUT_DIR / "projects_extracted.csv", index=False, encoding="utf-8")
    pd.DataFrame(inv_rows).to_csv(OUT_DIR / "pdf_inventory.csv", index=False, encoding="utf-8")

    review_df = df[df["needs_verification"]]
    review_df.to_csv(OUT_DIR / "review_missing_fields.csv", index=False, encoding="utf-8")

    mapping_df = df[["college_name", "normalized_college", "district"]].drop_duplicates().sort_values("normalized_college")
    mapping_df.to_csv(OUT_DIR / "college_name_mapping.csv", index=False, encoding="utf-8")

    print(f"\nDone! Total={len(df)} | Review={len(review_df)} | Sanctioned Sum=INR {df['sanctioned_amount'].dropna().sum():,.2f}")


if __name__ == "__main__":
    extract_with_pdfplumber()
