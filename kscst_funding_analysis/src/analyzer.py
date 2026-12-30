"""Analytical helper functions over cleaned KSCST SPP records."""
import pandas as pd


def get_top_colleges(df: pd.DataFrame, by: str = "approved_projects", limit: int = 15) -> pd.DataFrame:
    sub = df[df["standardized_college_name"] != "Not Available"]
    grouped = (
        sub.groupby(["standardized_college_name", "district"], as_index=False)
        .agg(
            approved_projects=("project_ref", "count"),
            total_sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values(by, ascending=False)
        .head(limit)
    )
    return grouped


def get_branch_summary(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby("department", as_index=False)
        .agg(
            approved_projects=("project_ref", "count"),
            total_sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("approved_projects", ascending=False)
    )


def get_district_summary(df: pd.DataFrame) -> pd.DataFrame:
    sub = df[df["district"] != "Not Available"]
    return (
        sub.groupby("district", as_index=False)
        .agg(
            participating_colleges=("standardized_college_name", "nunique"),
            approved_projects=("project_ref", "count"),
            total_sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("approved_projects", ascending=False)
    )
