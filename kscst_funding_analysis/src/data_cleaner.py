"""Data cleaning & standardization module for KSCST SPP records."""
import re
from typing import Tuple
import pandas as pd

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


def _normalize_college(name: str) -> str:
    if not name or name == "Not Available":
        return "Not Available"
    cleaned = re.sub(r"\s+", " ", name.upper()).strip(" ,.-")
    cleaned = cleaned.replace("&", "AND")
    return cleaned


def _infer_district(college_name: str) -> str:
    upper = college_name.upper()
    for kw, dist in DISTRICT_KEYWORDS.items():
        if kw in upper:
            return dist
    return "Not Available"


def _infer_department(text: str) -> str:
    upper = text.upper()
    for code, keywords in DEPT_RULES:
        for kw in keywords:
            if kw in upper:
                return code
    return "Other"


def clean_records(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Clean raw extracted records and build a college-name standardization table."""
    df = raw_df.copy()

    df["standardized_college_name"] = df["raw_college_name"].fillna("Not Available").apply(_normalize_college)
    df["district"] = df["raw_college_name"].fillna("").apply(_infer_district)
    df["department"] = df["raw_block_text"].fillna("").apply(_infer_department)

    # Mark unavailable financial / payment fields transparently
    df["payment_status"] = df.apply(
        lambda r: "Historical Payment Records Missing (40S–42S)"
        if not r["payment_history_available"]
        else ("Released Amount Not Available" if pd.isna(r["released_amount"]) else "Verified"),
        axis=1,
    )
    df["is_duplicate_in_series"] = df.duplicated(subset=["spp_series", "project_ref"], keep=False)

    # College standardization lookup table
    college_std = (
        df[["raw_college_name", "standardized_college_name", "district"]]
        .drop_duplicates()
        .sort_values(["standardized_college_name", "raw_college_name"])
        .reset_index(drop=True)
    )

    return df, college_std
