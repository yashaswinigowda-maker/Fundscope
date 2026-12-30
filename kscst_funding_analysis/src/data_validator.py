"""Data validation & quality reporting module."""
from typing import Dict
import pandas as pd


def validate_dataset(clean_df: pd.DataFrame, inv_df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Generate data-quality report, missing-data report, and year-wise consolidated dataset."""
    total_rows = len(clean_df)
    dup_count = int(clean_df["is_duplicate_in_series"].sum())
    missing_sanctioned = int(clean_df["sanctioned_amount"].isna().sum())
    missing_released = int(clean_df["released_amount"].isna().sum())
    missing_college = int((clean_df["raw_college_name"] == "Not Available").sum())
    missing_district = int((clean_df["district"] == "Not Available").sum())
    missing_payment_40_42 = int((~clean_df["payment_history_available"]).sum())

    quality_report = pd.DataFrame(
        [
            {"metric": "Total Extracted Project References", "value": total_rows, "notes": "Across 13 official KSCST SPP PDFs (40S–49S)"},
            {"metric": "Duplicate Project Refs Within Series", "value": dup_count, "notes": "Retained with is_duplicate_in_series=True flag"},
            {"metric": "Verified Sanctioned Amount Rows", "value": total_rows - missing_sanctioned, "notes": "Parsed directly from PDFs"},
            {"metric": "Missing Sanctioned Amount Rows", "value": missing_sanctioned, "notes": "Kept as NULL/Not Available; never invented"},
            {"metric": "Missing Released Amount Rows", "value": missing_released, "notes": "Kept strictly separate from sanctioned amounts"},
            {"metric": "Records from 40S–42S (No Payment History)", "value": missing_payment_40_42, "notes": "Historical payment records unavailable in source PDFs"},
            {"metric": "Unmapped College Name Rows", "value": missing_college, "notes": "Marked Not Available"},
            {"metric": "Unmapped District Rows", "value": missing_district, "notes": "Marked Not Available"},
        ]
    )

    missing_report = (
        clean_df.groupby(["spp_series", "academic_year"], as_index=False)
        .agg(
            total_records=("project_ref", "count"),
            missing_sanctioned=("sanctioned_amount", lambda s: int(s.isna().sum())),
            missing_released=("released_amount", lambda s: int(s.isna().sum())),
            missing_college=("raw_college_name", lambda s: int((s == "Not Available").sum())),
            missing_district=("district", lambda s: int((s == "Not Available").sum())),
            payment_history_available=("payment_history_available", "first"),
        )
        .sort_values("spp_series")
    )

    year_consolidated = (
        clean_df.groupby(["spp_series", "academic_year"], as_index=False)
        .agg(
            approved_projects=("project_ref", "count"),
            unique_colleges=("standardized_college_name", lambda s: int(s[s != "Not Available"].nunique())),
            total_sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
            avg_sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().mean()) if s.notna().any() else None),
            total_released_inr=("released_amount", lambda s: float(s.dropna().sum()) if s.notna().any() else None),
        )
        .sort_values("spp_series")
    )
    year_consolidated["yoy_project_growth_pct"] = (
        year_consolidated["approved_projects"].pct_change().mul(100).round(2)
    )

    return {
        "quality_report": quality_report,
        "missing_report": missing_report,
        "year_consolidated": year_consolidated,
        "pdf_inventory": inv_df,
    }
