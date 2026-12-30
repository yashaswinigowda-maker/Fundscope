"""Extract college-level NEFT released amounts across 43S-49S PDFs (no bank account/IFSC storage)."""
import re
from pathlib import Path
import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "data" / "processed"

NEFT_LINE_RE = re.compile(
    r"(\d{2}[-/]\d{2}[-/]\d{4})\s+NEFT\s+.*?\s+([\d,]{3,10}(?:\.\d{2})?)",
    re.I,
)

SERIES_FILES = [
    ("44S", "2020-21", "44S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf"),
    ("45S", "2021-22", "45S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf"),
    ("46S", "2022-23", "46S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf"),
    ("47S", "2023-24", "08_47S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf"),
    ("48S", "2024-25", "08_48S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf"),
    ("49S", "2025-26", "03_49S_SPP_Sanctioned_Projects_NEFT_Details_Receipt_of_Report_and_UC_Status.pdf"),
]


def extract_all():
    all_rows = []

    # Include already-verified 43S NEFT rows
    r43_path = OUT_DIR / "college_releases_43s.csv"
    if r43_path.exists():
        r43 = pd.read_csv(r43_path)
        for _, row in r43.iterrows():
            all_rows.append({
                "spp_series": "43S",
                "academic_year": "2019-20",
                "total_released_inr": float(row["total_released_inr"]),
                "source_pdf": row["source_pdf"],
                "page_number": int(row["page_number"]),
            })
        print(f"43S: {len(r43)} records | INR {r43['total_released_inr'].sum():,.0f}")

    for series, year, fname in SERIES_FILES:
        pdf_path = DATA_DIR / fname
        if not pdf_path.exists():
            print(f"{series}: MISSING PDF {fname}")
            continue

        doc = pymupdf.open(pdf_path)
        seen = set()
        s_rows = []
        for idx in range(len(doc)):
            txt = doc[idx].get_text("text") or ""
            if "NEFT" not in txt.upper():
                continue
            flat = re.sub(r"\s+", " ", txt)
            for m in NEFT_LINE_RE.finditer(flat):
                date_str = m.group(1)
                raw_amt = m.group(2).replace(",", "")
                try:
                    amt = float(raw_amt)
                except ValueError:
                    continue
                if amt < 500 or amt > 500000:
                    continue
                key = (series, date_str, amt, idx + 1)
                if key in seen:
                    continue
                seen.add(key)
                s_rows.append({
                    "spp_series": series,
                    "academic_year": year,
                    "total_released_inr": amt,
                    "source_pdf": fname,
                    "page_number": idx + 1,
                })
        doc.close()
        total = sum(r["total_released_inr"] for r in s_rows)
        print(f"{series}: {len(s_rows)} NEFT entries | INR {total:,.0f}")
        all_rows.extend(s_rows)

    df = pd.DataFrame(all_rows)
    out_path = OUT_DIR / "college_releases_all.csv"
    df.to_csv(out_path, index=False, encoding="utf-8")
    print(f"\nSaved {len(df)} total release records -> {out_path}")
    print(f"Grand Total Released (INR): {df['total_released_inr'].sum():,.0f}")


if __name__ == "__main__":
    extract_all()
