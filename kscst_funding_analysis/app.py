"""KSCST Funding Insights – 2016 to 2026 (Interactive Streamlit Dashboard)."""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

from src.database import load_table
from src.analyzer import get_top_colleges, get_branch_summary, get_district_summary

st.set_page_config(page_title="KSCST Funding Insights – 2016 to 2026", layout="wide")

DB_PATH = Path(__file__).resolve().parent / "outputs" / "kscst_funding.db"

# Theme toggle in sidebar
theme = st.sidebar.radio("Theme", ["Dark", "Light"], horizontal=True)
if theme == "Dark":
    st.markdown(
        "<style>.stApp{background-color:#071126;color:#f8fafc;}</style>",
        unsafe_allow_html=True,
    )
    plotly_template = "plotly_dark"
else:
    plotly_template = "plotly_white"

st.title("KSCST Funding Insights – 2016 to 2026")
st.caption("10-Year College-Wise Student Project Programme (40th–49th Series) | Verified Official PDFs Only")

if not DB_PATH.exists():
    st.error("SQLite database not found. Run `python run_pipeline.py` first.")
    st.stop()

df = load_table(DB_PATH, "projects_cleaned")
year_df = load_table(DB_PATH, "year_consolidated")
quality_df = load_table(DB_PATH, "data_quality_report")
missing_df = load_table(DB_PATH, "missing_data_report")

# Sidebar filters
st.sidebar.header("Filters")
selected_years = st.sidebar.multiselect(
    "Academic Year",
    options=sorted(df["academic_year"].unique()),
    default=sorted(df["academic_year"].unique()),
)
filtered = df[df["academic_year"].isin(selected_years)] if selected_years else df

tabs = st.tabs([
    "Overview",
    "Year-Wise Analysis",
    "College-Wise Analysis",
    "Branch & District Analysis",
    "Financial Analysis",
    "Data Quality & Sources",
])

# 1. OVERVIEW
with tabs[0]:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Approved Project Refs", f"{len(filtered):,}")
    c2.metric("Total Sanctioned (INR)", f"₹{filtered['sanctioned_amount'].dropna().sum():,.0f}")
    c3.metric("Participating Colleges", f"{filtered[filtered['standardized_college_name'] != 'Not Available']['standardized_college_name'].nunique():,}")
    c4.metric("Academic Years", f"{filtered['academic_year'].nunique()}")
    c5.metric("Payment Records", "43S–49S Partial / 40S–42S Missing")

    st.info("Note: Historical payment records for 40th–42nd Series are unavailable in source PDFs. Sanctioned amounts are never assumed equal to released amounts.")

# 2. YEAR-WISE ANALYSIS
with tabs[1]:
    fig1 = px.bar(year_df, x="academic_year", y="approved_projects", color="spp_series", title="Approved Projects by Academic Year", template=plotly_template)
    st.plotly_chart(fig1, use_container_width=True)

    fig2 = px.line(year_df, x="academic_year", y="total_sanctioned_inr", markers=True, title="Sanctioned Funding Trend (INR)", template=plotly_template)
    st.plotly_chart(fig2, use_container_width=True)
    st.dataframe(year_df, use_container_width=True)

# 3. COLLEGE-WISE ANALYSIS
with tabs[2]:
    search_col = st.text_input("Search College Name")
    top_proj = get_top_colleges(filtered, by="approved_projects", limit=15)
    fig3 = px.bar(top_proj, x="approved_projects", y="standardized_college_name", orientation="h", title="Top 15 Colleges by Approved Projects", template=plotly_template)
    st.plotly_chart(fig3, use_container_width=True)

    top_fund = get_top_colleges(filtered, by="total_sanctioned_inr", limit=15)
    st.subheader("Top 15 Colleges by Sanctioned Funding")
    st.dataframe(top_fund, use_container_width=True)

    if search_col:
        matches = filtered[filtered["standardized_college_name"].str.contains(search_col, case=False, na=False)]
        st.subheader(f"Matching Records ({len(matches):,})")
        st.dataframe(matches[["spp_series", "academic_year", "project_ref", "standardized_college_name", "department", "sanctioned_amount", "source_pdf", "page_number"]].head(200), use_container_width=True)

# 4. BRANCH & DISTRICT ANALYSIS
with tabs[3]:
    branch_df = get_branch_summary(filtered)
    fig4 = px.bar(branch_df, x="department", y="approved_projects", title="Branch-Wise Project Approvals", template=plotly_template)
    st.plotly_chart(fig4, use_container_width=True)

    dist_df = get_district_summary(filtered).head(15)
    fig5 = px.bar(dist_df, x="district", y="approved_projects", title="Top 15 Districts by Project Approvals", template=plotly_template)
    st.plotly_chart(fig5, use_container_width=True)

# 5. FINANCIAL ANALYSIS
with tabs[4]:
    st.subheader("Sanctioned vs. Actual Released Funding")
    st.warning("Actual released amounts are marked 'Not Available' where NEFT/release columns are not parsed or missing (40S–42S).")
    st.dataframe(missing_df, use_container_width=True)

# 6. DATA QUALITY & SOURCES
with tabs[5]:
    st.subheader("Data Quality Report")
    st.dataframe(quality_df, use_container_width=True)
    st.subheader("Sample Source References (PDF Filename & Page Number)")
    st.dataframe(filtered[["spp_series", "academic_year", "project_ref", "is_duplicate_in_series", "payment_status", "source_pdf", "page_number"]].head(100), use_container_width=True)
