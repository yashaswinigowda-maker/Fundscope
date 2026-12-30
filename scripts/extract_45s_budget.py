"""Extract BUDGET RECOMMENDED from 45S PDF into sanctioned_amount (without overwriting existing amounts)."""
import re
from pathlib import Path
import pandas as pd
import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = ROOT / "data" / "45S_SPP_Sanctioned_Projects_Receipt_of_Report_and_UC_Status.pdf"
CSV_PATH = ROOT / "data" / "processed" / "projects_extracted.csv"

REF_RE = re.compile(r"\b(45S_[A-Z0-9]+_[A-Z0-9]+)\b")
AMT_RE = re.compile(r"\b([1-9]\d{0,1},\d{3}(?:\.\d{2})?|[1-9]\d{3,4}(?:\.\d{2})?)\b")


def update_45s():
    doc = pymupdf.open(PDF_PATH)
    extracted = {}
    for p_idx in range(len(doc)):
        lines = [ln.strip() for ln in (doc[p_idx].get_text("text") or "").splitlines() if ln.strip()]
        for i, ln in enumerate(lines):
            m = REF_RE.search(ln)
            if not m:
                continue
            ref = m.group(1)
            if ref in extracted:
                continue
            block = []
            for j in range(i, min(len(lines), i + 16)):
                if j > i and REF_RE.search(lines[j]):
                    break
                block.append(lines[j])
            block_txt = " ".join(block)
            for am in AMT_RE.finditer(block_txt):
                val = float(am.group(1).replace(",", ""))
                if 1000.0 <= val <= 50000.0 and val % 500 == 0:
                    extracted[ref] = (val, p_idx + 1)
                    break
    doc.close()

    df = pd.read_csv(CSV_PATH)
    if "amount_source" not in df.columns:
        df["amount_source"] = ""

    updated = 0
    for idx, row in df[df["spp_series"] == "45S"].iterrows():
        if pd.notna(row["sanctioned_amount"]):
            continue
        ref = row["project_ref"]
        if ref in extracted:
            df.at[idx, "sanctioned_amount"] = extracted[ref][0]
            df.at[idx, "amount_source"] = "budget recommended"
            df.at[idx, "needs_verification"] = False
            updated += 1

    df.to_csv(CSV_PATH, index=False, encoding="utf-8")

    s45 = df[df["spp_series"] == "45S"]
    n_amt = int(s45["sanctioned_amount"].notna().sum())
    tot_amt = float(s45["sanctioned_amount"].dropna().sum())
    print(f"45S updated rows: {updated}")
    print(f"45S total sanctioned: INR {tot_amt:,.0f} ({n_amt} of {len(s45):,} projects)")
    print("\n3 Sample Projects:")
    print(s45[s45["amount_source"] == "budget recommended"][["project_ref", "college_name", "sanctioned_amount", "amount_source", "page_number"]].head(3).to_string(index=False))


if __name__ == "__main__":
    update_45s()
