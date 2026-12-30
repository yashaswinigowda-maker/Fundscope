"""End-to-end pipeline: PDF extraction -> cleaning -> validation -> CSV/Excel/SQLite."""
from pathlib import Path
import pandas as pd

from src.pdf_extractor import extract_raw_records
from src.data_cleaner import clean_records
from src.data_validator import validate_dataset
from src.database import save_to_sqlite

PROJECT_DIR = Path(__file__).resolve().parent
PDF_DIR = PROJECT_DIR.parent / "data"
OUT_DIR = PROJECT_DIR / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run():
    print("1. Extracting raw records from KSCST SPP PDFs...")
    raw_df, inv_df = extract_raw_records(PDF_DIR)
    raw_df.to_csv(OUT_DIR / "kscst_raw_extracted.csv", index=False, encoding="utf-8")

    print("2. Cleaning & standardizing records...")
    clean_df, college_std = clean_records(raw_df)
    clean_df.to_csv(OUT_DIR / "kscst_cleaned.csv", index=False, encoding="utf-8")
    college_std.to_csv(OUT_DIR / "college_standardization.csv", index=False, encoding="utf-8")

    print("3. Validating & building quality/missing/year-wise reports...")
    reports = validate_dataset(clean_df, inv_df)
    reports["quality_report"].to_csv(OUT_DIR / "data_quality_report.csv", index=False, encoding="utf-8")
    reports["missing_report"].to_csv(OUT_DIR / "missing_data_report.csv", index=False, encoding="utf-8")
    reports["year_consolidated"].to_csv(OUT_DIR / "year_wise_consolidated.csv", index=False, encoding="utf-8")

    print("4. Exporting consolidated Excel workbook...")
    xlsx_path = OUT_DIR / "kscst_10yr_consolidated.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        reports["year_consolidated"].to_excel(writer, sheet_name="Year_Wise_Summary", index=False)
        reports["quality_report"].to_excel(writer, sheet_name="Data_Quality_Report", index=False)
        reports["missing_report"].to_excel(writer, sheet_name="Missing_Data_Report", index=False)
        college_std.to_excel(writer, sheet_name="College_Standardization", index=False)
        inv_df.to_excel(writer, sheet_name="PDF_Inventory", index=False)
        clean_df.head(20000).to_excel(writer, sheet_name="Cleaned_Records", index=False)

    print("5. Saving to SQLite database...")
    db_path = OUT_DIR / "kscst_funding.db"
    save_to_sqlite(
        db_path,
        {
            "projects_cleaned": clean_df,
            "college_standardization": college_std,
            "year_consolidated": reports["year_consolidated"],
            "data_quality_report": reports["quality_report"],
            "missing_data_report": reports["missing_report"],
            "pdf_inventory": inv_df,
        },
    )

    print(f"\nPipeline complete! Outputs saved to: {OUT_DIR}")
    print(f"Total records: {len(clean_df):,} | Sanctioned total: INR {clean_df['sanctioned_amount'].sum():,.2f}")


if __name__ == "__main__":
    run()
