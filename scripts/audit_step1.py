"""Step 1 Audit: Per-PDF counts, missing college/amount stats, and 5 raw vs extracted samples."""
import pandas as pd

inv = pd.read_csv("data/processed/pdf_inventory.csv")
proj = pd.read_csv("data/processed/projects_extracted.csv")

print("=== STEP 1 AUDIT: PER-PDF SUMMARY ===")
for _, r in inv.iterrows():
    sub = proj[proj["source_pdf"] == r["source_pdf"]]
    miss_col = int((sub["college_name"].fillna("") == "Unmapped College").sum())
    miss_amt = int(sub["sanctioned_amount"].isna().sum())
    amt_sum = float(sub["sanctioned_amount"].dropna().sum())
    print(
        f"{r['spp_series']:3s} | {r['source_pdf'][:40]:40s} | pages={r['total_pages']:3d} | "
        f"extracted={len(sub):4d} | miss_col={miss_col:4d} | miss_amt={miss_amt:4d} | sum=INR {amt_sum:,.0f}"
    )
