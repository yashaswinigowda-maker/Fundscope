"""Extract college-level Batch 1 & Batch 2 released amounts from 43S NEFT Transaction Details tables."""
import re
from pathlib import Path
import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = ROOT / "data" / "43S_SPP_collegewise_status_projects_details_release_of_sanctiond_amount_after_evaluation.pdf"
OUT_PATH = ROOT / "data" / "processed" / "college_releases_43s.csv"

ROW_RE = re.compile(
    r"^\s*(\d{1,3})\s+([A-Z][A-Z0-9\s.,&()'/-]+?)\s+(\d+)\s+([\d,]+)\s+([\d,]+)\s+(\d+)\s+\S+\s+\d{2}-\d{2}-\d{4}\s+([\d,]+)\s+",
    re.M,
)


def extract_43s_releases():
    doc = pymupdf.open(PDF_PATH)
    rows = []
    seen_sl = set()

    for idx in range(len(doc)):
        txt = doc[idx].get_text("text") or ""
        if "NEFT TRANSACTION DETAILS" not in txt.upper():
            continue
        # Collapse whitespace per line after the NEFT heading
        after = txt[txt.upper().index("NEFT TRANSACTION DETAILS"):]
        flat = re.sub(r"\s+", " ", after)
        # Match: SlNo CollegeName TotalProj TotalSanctioned Batch1Released ... TransactionDate Batch2Released
        for m in re.finditer(
            r"Transaction\s+Date\s+(\d{1,3})\s+([A-Z][A-Z0-9\s.,&()'/-]+?)\s+(\d{1,3})\s+([\d,]{3,9})\s+([\d,]{3,9})\s+\d{1,3}\s+[A-Z0-9/-]+\s+\d{2}-\d{2}-\d{4}\s+([\d,]{1,9}|NIL|-)",
            flat,
            re.I,
        ):
            sl_no = int(m.group(1))
            if sl_no in seen_sl:
                continue
            seen_sl.add(sl_no)
            college = re.sub(r"\s+", " ", m.group(2)).strip(" ,.-")
            total_proj = int(m.group(3))
            sanctioned = float(m.group(4).replace(",", ""))
            batch1 = float(m.group(5).replace(",", ""))
            b2_raw = m.group(6).replace(",", "").strip().upper()
            batch2 = 0.0 if b2_raw in {"NIL", "-", ""} else float(b2_raw)
            rows.append({
                "sl_no": sl_no,
                "spp_series": "43S",
                "academic_year": "2019-20",
                "college_name": college,
                "projects_sanctioned": total_proj,
                "sanctioned_total_inr": sanctioned,
                "batch1_released_inr": batch1,
                "batch2_released_inr": batch2,
                "total_released_inr": batch1 + batch2,
                "source_pdf": PDF_PATH.name,
                "page_number": idx + 1,
            })
    doc.close()

    df = pd.DataFrame(rows)
    df.to_csv(OUT_PATH, index=False, encoding="utf-8")
    print(f"Extracted {len(df)} college NEFT rows from 43S PDF -> {OUT_PATH}")
    if not df.empty:
        print(f"Total Sanctioned (43S NEFT): INR {df['sanctioned_total_inr'].sum():,.0f}")
        print(f"Total Released   (43S NEFT): INR {df['total_released_inr'].sum():,.0f}")
        mit = df[df["college_name"].str.contains("MAHARAJA", case=False)]
        if not mit.empty:
            print("\nMIT Check:")
            print(mit[["sl_no", "college_name", "sanctioned_total_inr", "batch1_released_inr", "batch2_released_inr", "total_released_inr", "page_number"]].to_string(index=False))


if __name__ == "__main__":
    extract_43s_releases()
