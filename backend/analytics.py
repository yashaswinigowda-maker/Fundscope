"""Phase 5: Analytics layer over verified processed KSCST SPP datasets."""
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"


def _load_tables():
    inv = pd.read_csv(PROCESSED_DIR / "pdf_inventory.csv")
    proj = pd.read_csv(PROCESSED_DIR / "projects_extracted.csv")
    return inv, proj


def _unique_amount(values):
    amounts = values.dropna().unique()
    return float(amounts[0]) if len(amounts) == 1 else None


def get_dataset_overview() -> Dict[str, Any]:
    """Return high-level verified counts and totals across all uploaded KSCST SPP PDFs."""
    inv, proj = _load_tables()
    valid_colleges = proj[proj["college_name"].fillna("") != "Unmapped College"]["college_name"].nunique()
    unique_projects = proj.groupby(["spp_series", "project_ref"], as_index=False).agg(
        sanctioned_amount=("sanctioned_amount", _unique_amount),
        released_amount=("released_amount", _unique_amount),
    )
    sanctioned_sum = float(unique_projects["sanctioned_amount"].dropna().sum())
    sanctioned_count = int(unique_projects["sanctioned_amount"].notna().sum())
    released_count = int(unique_projects["released_amount"].notna().sum())
    released_sum = float(unique_projects["released_amount"].dropna().sum()) if released_count > 0 else None
    released_series_note = "Not recorded"

    rel_all_path = PROCESSED_DIR / "college_releases_all.csv"
    rel_43s_path = PROCESSED_DIR / "college_releases_43s.csv"
    if rel_all_path.exists():
        rel_df = pd.read_csv(rel_all_path)
        if not rel_df.empty:
            released_sum = float(rel_df["total_released_inr"].sum())
            released_count = int(len(rel_df))
            covered = sorted(rel_df["spp_series"].dropna().unique().tolist())
            released_series_note = ", ".join(covered)
    elif rel_43s_path.exists():
        rel_df = pd.read_csv(rel_43s_path)
        if not rel_df.empty:
            released_sum = float(rel_df["total_released_inr"].sum())
            released_count = int(len(rel_df))
            released_series_note = "43S only"

    return {
        "total_pdfs": int(len(inv)),
        "total_pages": int(inv["total_pages"].sum()),
        "total_project_refs": int(len(unique_projects)),
        "colleges_covered": int(valid_colleges),
        "total_sanctioned_inr": sanctioned_sum,
        "sanctioned_rows_verified": sanctioned_count,
        "total_released_inr": released_sum,
        "released_rows_verified": released_count,
        "released_series_note": released_series_note,
        "duplicate_refs_flagged": int(proj["is_duplicate_ref_in_series"].sum()),
        "missing_sanctioned_amount_rows": int(unique_projects["sanctioned_amount"].isna().sum()),
        "missing_released_amount_rows": int(unique_projects["released_amount"].isna().sum()),
        "scope_note": "KSCST SPP funding represents student project sponsorship only, not total government funding.",
    }


def get_projects_by_series(spp_series: Optional[str] = None) -> Dict[str, Any]:
    """Return project reference counts and verified sanctioned totals grouped by SPP series."""
    inv, proj = _load_tables()
    df = proj.copy()
    inv_df = inv.copy()

    if spp_series:
        target = spp_series.strip().upper()
        df = df[df["spp_series"].str.upper() == target]
        inv_df = inv_df[inv_df["spp_series"].str.upper() == target]

    if df.empty:
        return {
            "status": "no_match",
            "filter": {"spp_series": spp_series},
            "message": "The requested information is unavailable in the verified KSCST SPP records. Try removing or changing the spp_series filter (available: 40S-49S).",
            "results": [],
        }

    df = (
        df.groupby(["spp_series", "academic_year", "project_ref"], as_index=False)
        .agg(
            duplicates_flagged=("is_duplicate_ref_in_series", "max"),
            sanctioned_amount=("sanctioned_amount", _unique_amount),
            released_amount=("released_amount", _unique_amount),
        )
    )
    grouped = (
        df.groupby(["spp_series", "academic_year"], as_index=False)
        .agg(
            project_refs=("project_ref", "count"),
            duplicates_flagged=("duplicates_flagged", "sum"),
            sanctioned_amount_verified=("sanctioned_amount", lambda s: int(s.notna().sum())),
            sanctioned_total_inr=(
                "sanctioned_amount",
                lambda s: float(s.dropna().sum()) if s.notna().any() else None,
            ),
            released_amount_verified=("released_amount", lambda s: int(s.notna().sum())),
        )
        .sort_values("spp_series")
    )

    # Merge college-level NEFT released totals by series
    rel_all_path = PROCESSED_DIR / "college_releases_all.csv"
    if rel_all_path.exists():
        rel_df = pd.read_csv(rel_all_path)
        rel_grp = rel_df.groupby("spp_series", as_index=False).agg(
            released_total_inr=("total_released_inr", "sum"),
            released_entries=("total_released_inr", "count"),
        )
        grouped = grouped.merge(rel_grp, on="spp_series", how="left")
        grouped["released_total_inr"] = grouped["released_total_inr"].fillna(0.0)
        grouped["released_entries"] = grouped["released_entries"].fillna(0).astype(int)
    else:
        grouped["released_total_inr"] = 0.0
        grouped["released_entries"] = 0

    sources = inv_df[["spp_series", "academic_year", "source_pdf", "total_pages"]].to_dict(orient="records")
    return {
        "status": "ok",
        "filter": {"spp_series": spp_series},
        "results": grouped.to_dict(orient="records"),
        "sources": sources,
    }


def get_department_distribution() -> List[Dict[str, Any]]:
    """Return project counts and verified sanctioned totals by department."""
    _, proj = _load_tables()
    grouped = (
        proj.groupby("department", as_index=False)
        .agg(
            project_refs=("project_ref", "count"),
            sanctioned_total_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("project_refs", ascending=False)
    )
    return grouped.to_dict(orient="records")


def get_district_distribution(limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """Return project counts and verified sanctioned totals by Karnataka district."""
    _, proj = _load_tables()
    df = proj[proj["district"].fillna("") != "Other / Unmapped"]
    grouped = (
        df.groupby("district", as_index=False)
        .agg(
            project_refs=("project_ref", "count"),
            sanctioned_total_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("project_refs", ascending=False)
    )
    if limit is not None:
        grouped = grouped.head(limit)
    return grouped.to_dict(orient="records")


def get_top_colleges(limit: int = 10) -> List[Dict[str, Any]]:
    """Return top colleges by verified sanctioned funding (and project count)."""
    _, proj = _load_tables()
    df = proj[proj["college_name"].fillna("") != "Unmapped College"]
    grouped = (
        df.groupby(["college_name", "district"], as_index=False)
        .agg(
            project_refs=("project_ref", "count"),
            sanctioned_total_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values(["sanctioned_total_inr", "project_refs"], ascending=[False, False])
        .head(limit)
    )
    return grouped.to_dict(orient="records")


def _norm_text(s: str) -> str:
    import re
    s = s.lower().strip()
    s = s.replace("mysore", "mysuru").replace("bangalore", "bengaluru")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _extract_year_filters(query: str) -> List[str]:
    import re
    m_range = re.search(r"\b(20\d{2})\s*[-–]\s*(\d{2})\b", query)
    if m_range:
        return [f"{m_range.group(1)}-{m_range.group(2)}"]
    m_plain = re.search(r"\b(20\d{2})\b", query)
    if m_plain:
        yr = int(m_plain.group(1))
        prev_yr = f"{yr - 1}-{str(yr)[-2:]}"
        curr_yr = f"{yr}-{str(yr + 1)[-2:]}"
        return [prev_yr, curr_yr]
    return []


def query_college_funding(query: str) -> Dict[str, Any]:
    """Detect a college in the query, filter verified records, and compute exact totals in Python."""
    import re
    from difflib import SequenceMatcher
    _, proj = _load_tables()
    df = proj[proj["college_name"].fillna("") != "Unmapped College"].copy()
    df["norm_college"] = df["college_name"].apply(_norm_text)

    # Build canonical college groups (preserving distinct campuses like Thandavapura vs Mysuru)
    unique_colleges = sorted(df["college_name"].unique().tolist())
    q_norm = _norm_text(query)

    # Stopwords to remove when matching college names
    stop = {"how", "much", "fund", "funding", "details", "department", "departments", "wise", "branch", "branches", "received", "recieved", "sanctioned", "in", "the", "year", "of", "for", "college", "show", "get", "total", "amount", "projects"}
    q_tokens = [t for t in q_norm.split() if t not in stop and not t.isdigit()]
    q_clean = " ".join(q_tokens)

    exact_matches = [c for c in unique_colleges if _norm_text(c) == q_clean]
    if exact_matches:
        matched_names = exact_matches
        sub = df[df["college_name"].isin(matched_names)].copy()
        year_filters = _extract_year_filters(query)
        if year_filters:
            sub = sub[sub["academic_year"].isin(year_filters)]
        if sub.empty:
            return {"status": "no_match", "verified": False, "college_name": matched_names[0], "year_filters": year_filters, "message": f"No records found for {matched_names[0]}."}
        total_sanctioned = float(sub["sanctioned_amount"].dropna().sum())
        with_amt = int(sub["sanctioned_amount"].notna().sum())
        without_amt = int(sub["sanctioned_amount"].isna().sum())
        by_year = sub.groupby(["academic_year", "spp_series"], as_index=False).agg(project_count=("project_ref", "count"), sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())), missing_amount_count=("sanctioned_amount", lambda s: int(s.isna().sum()))).sort_values("academic_year").to_dict(orient="records")
        projects_list = [{"project_ref": r["project_ref"], "academic_year": r["academic_year"], "spp_series": r["spp_series"], "department": r["department"], "sanctioned_amount": None if pd.isna(r["sanctioned_amount"]) else float(r["sanctioned_amount"]), "source_pdf": r["source_pdf"], "page_number": int(r["page_number"])} for _, r in sub.head(15).iterrows()]
        return {"status": "ok", "verified": True, "college_name": matched_names[0], "year_filters": year_filters, "total_projects": int(len(sub)), "projects_with_amount": with_amt, "projects_without_amount": without_amt, "total_sanctioned_inr": total_sanctioned, "year_wise_breakup": by_year, "projects": projects_list}

    scored = []
    for col in unique_colleges:
        c_norm = _norm_text(col)
        # Check token overlap + sequence similarity
        c_tokens = set(c_norm.split())
        overlap = sum(1 for t in q_tokens if t in c_tokens)
        ratio = SequenceMatcher(None, q_clean, c_norm).ratio() if q_clean else 0.0
        score = overlap * 0.25 + ratio
        if overlap >= 2 or ratio >= 0.62:
            scored.append((score, col, c_norm))

    scored.sort(reverse=True)
    if not scored:
        # Suggest closest college names
        suggestions = sorted(
            [(SequenceMatcher(None, q_clean, _norm_text(c)).ratio(), c) for c in unique_colleges],
            reverse=True,
        )[:3]
        return {
            "status": "no_match",
            "verified": False,
            "message": "No matching college found in the verified KSCST SPP records.",
            "suggestions": [s[1] for s in suggestions],
        }

    # Collapse leading society/brand prefixes while retaining the college and location.
    # This avoids treating the same campus as ambiguous when records spell its prefix differently.
    top_score = scored[0][0]
    top_matches = [c for sc, c, _ in scored if sc >= top_score - 0.12]
    distinct_campuses = {}
    for c in top_matches:
        tokens = _norm_text(c).split()
        if "college" in tokens:
            tokens = tokens[tokens.index("college"):]
        key = " ".join(tokens)
        distinct_campuses.setdefault(key, []).append(c)

    if len(distinct_campuses) > 1:
        campus_list = [vals[0] for vals in distinct_campuses.values()][:5]
        return {
            "status": "ambiguous",
            "verified": False,
            "message": f"Multiple colleges/campuses matched your query. Please specify which one: {', '.join(campus_list)}",
            "candidates": campus_list,
        }

    matched_names = list(distinct_campuses.values())[0]
    sub = df[df["college_name"].isin(matched_names)].copy()
    year_filters = _extract_year_filters(query)
    m_series = re.search(r"\b(4[0-9])S\b", query, re.I)
    series_filter = f"{m_series.group(1)}S" if m_series else None
    if year_filters:
        sub = sub[sub["academic_year"].isin(year_filters)]
    if series_filter:
        sub = sub[sub["spp_series"] == series_filter]

    if sub.empty:
        return {
            "status": "no_match",
            "verified": False,
            "college_name": matched_names[0],
            "college_names": matched_names,
            "year_filters": year_filters,
            "series_filter": series_filter,
            "message": f"No records found for {matched_names[0]} in academic year(s) {', '.join(year_filters)}.",
        }

    total_sanctioned = float(sub["sanctioned_amount"].dropna().sum())
    with_amt = int(sub["sanctioned_amount"].notna().sum())
    without_amt = int(sub["sanctioned_amount"].isna().sum())

    by_year = (
        sub.groupby(["academic_year", "spp_series"], as_index=False)
        .agg(
            project_count=("project_ref", "count"),
            sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
            missing_amount_count=("sanctioned_amount", lambda s: int(s.isna().sum())),
        )
        .sort_values("academic_year")
        .to_dict(orient="records")
    )

    projects_list = [
        {
            "project_ref": r["project_ref"],
            "academic_year": r["academic_year"],
            "spp_series": r["spp_series"],
            "department": r["department"],
            "sanctioned_amount": None if pd.isna(r["sanctioned_amount"]) else float(r["sanctioned_amount"]),
            "source_pdf": r["source_pdf"],
            "page_number": int(r["page_number"]),
        }
        for _, r in sub.head(15).iterrows()
    ]

    return {
        "status": "ok",
        "verified": True,
        "college_name": matched_names[0],
        "college_names": matched_names,
        "year_filters": year_filters,
        "series_filter": series_filter,
        "total_projects": int(len(sub)),
        "projects_with_amount": with_amt,
        "projects_without_amount": without_amt,
        "total_sanctioned_inr": total_sanctioned,
        "year_wise_breakup": by_year,
        "projects": projects_list,
    }


DEPT_ALIASES = {
    "CSE": ["cse", "computer science and engineering", "computer science"],
    "ECE": ["ece", "electronics and communication engineering", "electronics and communication"],
    "ME": ["mechanical engineering", "mechanical", "mech"],
    "EEE": ["eee", "electrical and electronics engineering", "electrical and electronics"],
    "CIVIL": ["civil engineering", "civil"],
    "ISE": ["ise", "information science and engineering", "information science"],
    "AI/ML": ["ai/ml", "ai&ml", "artificial intelligence", "machine learning"],
    "BIOTECH": ["biotech", "biotechnology"],
    "CHEM": ["chemical engineering", "chemical"],
    "AERO": ["aeronautical", "aerospace"],
    "MCA": ["mca", "master of computer applications"],
}


def query_department_funding(query: str) -> Dict[str, Any]:
    """Detect department/branch questions and compute exact totals from project-level records."""
    import re
    q_low = query.lower()
    matched_depts = []
    for code, aliases in DEPT_ALIASES.items():
        if any(re.search(rf"\b{re.escape(a)}\b", q_low) for a in aliases):
            matched_depts.append(code)

    is_dept_query = bool(matched_depts) or bool(re.search(r"\b(department|departments|branch|branches)\b", q_low))
    if not is_dept_query:
        return {"status": "not_department_query"}

    _, proj = _load_tables()
    sub = proj.copy()
    year_filters = _extract_year_filters(query)
    if year_filters:
        sub = sub[sub["academic_year"].isin(year_filters)]

    if len(matched_depts) == 1:
        dept_code = matched_depts[0]
        sub = sub[sub["department"] == dept_code]
        if sub.empty:
            return {"status": "no_match", "verified": False, "message": f"No records found for {dept_code}."}

        by_year = (
            sub.groupby(["academic_year", "spp_series"], as_index=False)
            .agg(
                project_count=("project_ref", "count"),
                with_amount=("sanctioned_amount", lambda s: int(s.notna().sum())),
                sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
            )
            .sort_values("academic_year")
            .to_dict(orient="records")
        )
        cites = sub[["source_pdf", "page_number"]].drop_duplicates().head(5).to_dict(orient="records")
        return {
            "status": "ok",
            "mode": "single_department",
            "verified": True,
            "department": dept_code,
            "year_filters": year_filters,
            "total_projects": int(len(sub)),
            "with_amount": int(sub["sanctioned_amount"].notna().sum()),
            "without_amount": int(sub["sanctioned_amount"].isna().sum()),
            "total_sanctioned_inr": float(sub["sanctioned_amount"].dropna().sum()),
            "rows": by_year,
            "citations": cites,
        }

    if matched_depts:
        sub = sub[sub["department"].isin(matched_depts)]

    grouped = (
        sub.groupby("department", as_index=False)
        .agg(
            total_projects=("project_ref", "count"),
            with_amount=("sanctioned_amount", lambda s: int(s.notna().sum())),
            sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("sanctioned_inr", ascending=False)
    )
    rows = grouped.to_dict(orient="records")
    cites = sub[["source_pdf", "page_number"]].drop_duplicates().head(5).to_dict(orient="records")
    return {
        "status": "ok",
        "mode": "comparison",
        "verified": True,
        "year_filters": year_filters,
        "total_projects": int(len(sub)),
        "with_amount": int(sub["sanctioned_amount"].notna().sum()),
        "without_amount": int(sub["sanctioned_amount"].isna().sum()),
        "total_sanctioned_inr": float(sub["sanctioned_amount"].dropna().sum()),
        "rows": rows,
        "citations": cites,
    }


def _fmt_indian(val: float) -> str:
    n = int(round(val))
    s = str(abs(n))
    if len(s) <= 3:
        res = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        res = ",".join(reversed(parts)) + "," + last3
    return f"-₹{res}" if n < 0 else f"₹{res}"


def answer_structured_query(query: str) -> Dict[str, Any]:
    """Extract all filters (college, department, year/series, intent) and compute exact grouped results."""
    import re
    q_low = query.lower()

    # 1. Extract intent
    intent = "list"
    if re.search(r"\b(highest|top|most|maximum)\b", q_low):
        intent = "highest"
    elif re.search(r"\b(lowest|least|minimum)\b", q_low):
        intent = "lowest"
    elif re.search(r"\b(compare|comparison|vs)\b", q_low):
        intent = "compare"
    elif re.search(r"\b(trend|year-wise|year wise|yearly)\b", q_low):
        intent = "trend"

    # 2. Extract department(s)
    matched_depts = []
    for code, aliases in DEPT_ALIASES.items():
        if any(re.search(rf"\b{re.escape(a)}\b", q_low) for a in aliases):
            matched_depts.append(code)
    mentions_dept_word = bool(re.search(r"\b(department|departments|branch|branches)\b", q_low))

    # 3. Extract year / series
    year_filters = _extract_year_filters(query)
    m_ser = re.search(r"\b(4[0-9])S\b", query, re.I)
    series_filter = f"{m_ser.group(1)}S" if m_ser else None

    # 4. Extract college (if any)
    col_res = query_college_funding(query)
    college_matched = col_res.get("status") == "ok"
    college_name = col_res.get("college_name") if college_matched else None

    # If user explicitly named a college (e.g. "in <college>" or "at <college>" or "of <college>") but it didn't match, never fall back to statewide!
    if col_res.get("status") == "ambiguous":
        return {"status": "ambiguous", "verified": False, "partial_data": False, "answer": col_res["message"], "filters": {"college": "ambiguous"}}
    if col_res.get("status") == "no_match" and col_res.get("college_name"):
        return {"status": "no_match", "verified": False, "partial_data": False, "answer": col_res["message"], "filters": {"college": col_res.get("college_name"), "years": year_filters}}

    _, proj = _load_tables()
    sub = proj.copy()

    if college_name:
        sub = sub[sub["college_name"].apply(_norm_text) == _norm_text(college_name)]
    if year_filters:
        sub = sub[sub["academic_year"].isin(year_filters)]
    if series_filter:
        sub = sub[sub["spp_series"] == series_filter]
    if matched_depts:
        sub = sub[sub["department"].isin(matched_depts)]

    if sub.empty:
        return {
            "status": "no_match",
            "verified": False,
            "partial_data": False,
            "filters": {"college": college_name, "departments": matched_depts, "years": year_filters, "series": series_filter, "intent": intent},
            "answer": "No matching records found for the specified filters.",
            "citations": [],
        }

    yr_label = ", ".join(year_filters) if year_filters else (series_filter or "All years")
    dept_label = ", ".join(matched_depts) if matched_depts else "All departments"
    header = f"{college_name or 'Karnataka (All Colleges)'} | {yr_label}" + (f" | {dept_label}" if matched_depts else "")

    with_amt = int(sub["sanctioned_amount"].notna().sum())
    without_amt = int(sub["sanctioned_amount"].isna().sum())
    total_amt = float(sub["sanctioned_amount"].dropna().sum())
    partial_data = without_amt > 0
    cites = sub[["source_pdf", "page_number"]].drop_duplicates().head(5).to_dict(orient="records")

    # Case A: College + Department breakdown (e.g. "which department receives funds in MIT Mysuru")
    if college_name and (mentions_dept_word or (not matched_depts and intent != "trend")):
        grp = (
            sub.groupby("department", as_index=False)
            .agg(
                total_projects=("project_ref", "count"),
                with_amount=("sanctioned_amount", lambda s: int(s.notna().sum())),
                sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
            )
            .sort_values(["with_amount", "sanctioned_inr", "total_projects"], ascending=[False, False, False])
        )
        valid_rows = grp[grp["with_amount"] > 0]
        hi = valid_rows.iloc[0]["department"] if not valid_rows.empty else "N/A"
        lo = valid_rows.iloc[-1]["department"] if not valid_rows.empty else "N/A"
        summary = (
            f"{header}\n"
            f"Highest department (with amounts): {hi} | Lowest: {lo}.\n"
            f"Total: {len(sub)} projects ({with_amt} with amount, {without_amt} without amount)."
        )
        lines = [
            "| Department | Total Projects | Projects with Amount | Sanctioned Amount |",
            "| :--- | ---: | ---: | ---: |",
        ]
        for _, r in grp.iterrows():
            amt_str = _fmt_indian(r["sanctioned_inr"]) if r["with_amount"] > 0 else "Not recorded"
            lines.append(f"| {r['department']} | {r['total_projects']} | {r['with_amount']} | {amt_str} |")
        lines.append(f"| **Total** | **{len(sub)}** | **{with_amt}** | **{_fmt_indian(total_amt)}** |")
        return {
            "status": "ok",
            "verified": True,
            "partial_data": partial_data,
            "filters": {"college": college_name, "departments": matched_depts, "years": year_filters, "intent": intent},
            "answer": summary + "\n\n" + "\n".join(lines),
            "citations": cites,
        }

    # Case B: Highest college for a department (e.g. "Which college got the highest ECE funding?")
    if not college_name and intent == "highest":
        grp = (
            sub[sub["college_name"] != "Unmapped College"]
            .groupby("college_name", as_index=False)
            .agg(
                total_projects=("project_ref", "count"),
                with_amount=("sanctioned_amount", lambda s: int(s.notna().sum())),
                sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
            )
            .sort_values(["sanctioned_inr", "total_projects"], ascending=[False, False])
            .head(10)
        )
        leader = grp.iloc[0]
        summary = (
            f"{header}\n"
            f"Highest college: {leader['college_name']} ({_fmt_indian(leader['sanctioned_inr'])} across {leader['total_projects']} projects).\n"
            f"Missing amounts in filter: {without_amt} of {len(sub)} projects."
        )
        lines = [
            "| Rank | College | Projects | Sanctioned Amount |",
            "| ---: | :--- | ---: | ---: |",
        ]
        for idx, (_, r) in enumerate(grp.iterrows(), start=1):
            amt_str = _fmt_indian(r["sanctioned_inr"]) if r["with_amount"] > 0 else "Not recorded"
            lines.append(f"| {idx} | {r['college_name']} | {r['total_projects']} | {amt_str} |")
        return {
            "status": "ok",
            "verified": True,
            "partial_data": partial_data,
            "filters": {"college": None, "departments": matched_depts, "years": year_filters, "intent": intent},
            "answer": summary + "\n\n" + "\n".join(lines),
            "citations": cites,
        }

    # Case C: College year-wise / trend
    if college_name:
        grp = (
            sub.groupby(["academic_year", "spp_series"], as_index=False)
            .agg(
                total_projects=("project_ref", "count"),
                with_amount=("sanctioned_amount", lambda s: int(s.notna().sum())),
                sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
            )
            .sort_values("academic_year")
        )
        summary = (
            f"{header}\n"
            f"Total sanctioned: {_fmt_indian(total_amt)} across {len(sub)} projects ({with_amt} with amount, {without_amt} without amount)."
        )
        lines = [
            "| Academic Year | SPP Series | Projects | Sanctioned Amount |",
            "| :--- | :--- | ---: | ---: |",
        ]
        for _, r in grp.iterrows():
            amt_str = _fmt_indian(r["sanctioned_inr"]) if r["with_amount"] > 0 else "Not recorded"
            lines.append(f"| {r['academic_year']} | {r['spp_series']} | {r['total_projects']} | {amt_str} |")
        lines.append(f"| **Total** | **All** | **{len(sub)}** | **{_fmt_indian(total_amt)}** |")
        return {
            "status": "ok",
            "verified": True,
            "partial_data": partial_data,
            "filters": {"college": college_name, "departments": matched_depts, "years": year_filters, "intent": intent},
            "answer": summary + "\n\n" + "\n".join(lines),
            "citations": cites,
        }

    # Case D: Statewide Year-wise / Trend query (e.g. "Show year-wise trends.")
    if not college_name and intent == "trend":
        series_res = get_projects_by_series(series_filter)
        rows = series_res.get("results", [])
        tot_proj = sum(int(r.get("project_refs", 0)) for r in rows)
        tot_sanc = sum(float(r.get("sanctioned_total_inr", 0)) for r in rows)
        tot_rel = sum(float(r.get("released_total_inr", 0)) for r in rows)
        summary = (
            f"Karnataka (All Colleges) | 40S–49S (2016–2026) Year-wise Trend\n"
            f"Total Sanctioned: {_fmt_indian(tot_sanc)} | Total Released: {_fmt_indian(tot_rel)} across {tot_proj:,} project references."
        )
        lines = [
            "| Academic Year | SPP Series | Projects | Sanctioned | Released |",
            "| :--- | :--- | ---: | ---: | ---: |",
        ]
        for r in rows:
            s_val = float(r.get("sanctioned_total_inr", 0))
            r_val = float(r.get("released_total_inr", 0))
            s_str = _fmt_indian(s_val) if s_val > 0 else "Not published"
            r_str = _fmt_indian(r_val) if r_val > 0 else "Not published"
            lines.append(f"| {r['academic_year']} | {r['spp_series']} | {r['project_refs']:,} | {s_str} | {r_str} |")
        lines.append(f"| **Total** | **40S–49S** | **{tot_proj:,}** | **{_fmt_indian(tot_sanc)}** | **{_fmt_indian(tot_rel)}** |")
        return {
            "status": "ok",
            "verified": True,
            "partial_data": True,
            "filters": {"college": None, "departments": matched_depts, "years": year_filters, "intent": intent},
            "answer": summary + "\n\n" + "\n".join(lines),
            "citations": [{"source_pdf": s["source_pdf"], "page_number": 1} for s in series_res.get("sources", [])[:5]],
        }

    return {"status": "fallback"}


def get_college_list() -> List[Dict[str, Any]]:
    """Return all unique colleges with district, project count, and sanctioned total."""
    _, proj = _load_tables()
    df = proj[proj["college_name"].fillna("") != "Unmapped College"]
    grouped = (
        df.groupby(["college_name", "district"], as_index=False)
        .agg(
            total_projects=("project_ref", "count"),
            sanctioned_total_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("total_projects", ascending=False)
    )
    return grouped.to_dict(orient="records")


def get_college_profile(college_name: str) -> Dict[str, Any]:
    """Return complete funding profile for a single college + district average comparison."""
    _, proj = _load_tables()
    sub = proj[proj["college_name"].str.upper() == college_name.strip().upper()]
    if sub.empty:
        return {"status": "no_match", "college_name": college_name}

    district = str(sub["district"].iloc[0])
    total_projects = int(len(sub))
    total_sanctioned = float(sub["sanctioned_amount"].dropna().sum())
    with_amt = int(sub["sanctioned_amount"].notna().sum())

    # District average
    dist_df = proj[(proj["district"] == district) & (proj["college_name"] != "Unmapped College")]
    dist_colleges = max(int(dist_df["college_name"].nunique()), 1)
    dist_avg_sanctioned = float(dist_df["sanctioned_amount"].dropna().sum()) / dist_colleges
    dist_avg_projects = float(len(dist_df)) / dist_colleges

    by_year = (
        sub.groupby(["academic_year", "spp_series"], as_index=False)
        .agg(
            projects=("project_ref", "count"),
            with_amount=("sanctioned_amount", lambda s: int(s.notna().sum())),
            sanctioned_inr=("sanctioned_amount", lambda s: float(s.dropna().sum())),
        )
        .sort_values("academic_year")
        .to_dict(orient="records")
    )
    return {
        "status": "ok",
        "college_name": str(sub["college_name"].iloc[0]),
        "district": district,
        "total_projects": total_projects,
        "with_amount": with_amt,
        "total_sanctioned_inr": total_sanctioned,
        "district_avg_sanctioned_inr": round(dist_avg_sanctioned, 2),
        "district_avg_projects": round(dist_avg_projects, 1),
        "year_wise": by_year,
    }
