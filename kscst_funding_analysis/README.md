# KSCST – 10-Year College-Wise Student Project Funding Analysis (2016–2026)

## Overview
Analyzes official KSCST Student Project Programme (SPP) PDFs from the **40th to 49th Series (2016–17 to 2025–26)** using Python, Pandas, NumPy, PyMuPDF, SQLite, Plotly, and Streamlit.

## Project Structure
- `src/pdf_extractor.py` — Extracts raw project records & PDF inventory with `source_pdf` and `page_number`.
- `src/data_cleaner.py` — Normalizes college names, districts, and departments; flags duplicates and missing payment history (40S–42S).
- `src/data_validator.py` — Builds data-quality, missing-data, and year-wise consolidated reports.
- `src/database.py` — Persists processed tables into SQLite (`outputs/kscst_funding.db`).
- `src/analyzer.py` — College, branch, and district analytical aggregations.
- `run_pipeline.py` — Runs the full pipeline and exports CSV, Excel, and SQLite outputs.
- `app.py` — Interactive Streamlit dashboard (**KSCST Funding Insights – 2016 to 2026**).

## Setup & Execution (Windows)
```powershell
pip install -r kscst_funding_analysis/requirements.txt
python kscst_funding_analysis/run_pipeline.py
streamlit run kscst_funding_analysis/app.py
```
