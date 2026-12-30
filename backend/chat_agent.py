"""Deterministic tool router for evidence-backed KSCST funding analysis."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd

from backend.analytics import (
    PROCESSED_DIR,
    _extract_year_filters,
    _norm_text,
    query_college_funding,
)

NO_DATA_ANSWER = (
    "Sorry, the requested information is not available in the currently processed KSCST records."
)
PROJECTS_PATH = PROCESSED_DIR / "projects_extracted.csv"
RELEASES_PATH = PROCESSED_DIR / "college_releases_all.csv"

_QUERY_STOPWORDS = {
    "a", "an", "and", "are", "across", "amount", "amounts", "by", "college",
    "colleges", "compare", "department", "departments", "did", "display",
    "for", "fund",     "funded", "funding", "find", "get", "got", "highest", "how",
    "in", "is", "it", "me", "of", "on", "project", "projects", "received",
    "show", "the", "to", "total", "trend", "trends", "what", "which", "who",
    "academic", "particular", "year", "yearly", "year-wise",
}


def _format_inr(amount: Any) -> str:
    rounded = int(round(float(amount)))
    digits = str(abs(rounded))
    if len(digits) > 3:
        rest, last = digits[:-3], digits[-3:]
        groups = []
        while rest:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        digits = ",".join(groups + [last])
    return f"{'-' if rounded < 0 else ''}₹{digits}"


@lru_cache(maxsize=1)
def _project_records() -> pd.DataFrame:
    if not PROJECTS_PATH.is_file():
        raise FileNotFoundError(f"Processed project data not found: {PROJECTS_PATH.name}")
    projects = pd.read_csv(PROJECTS_PATH, low_memory=False)
    rows = []
    for _, group in projects.groupby(["spp_series", "project_ref"], sort=False, dropna=False):
        row = group.iloc[0].copy()
        for column in ("sanctioned_amount", "released_amount"):
            amounts = group[column].dropna().unique()
            row[column] = amounts[0] if len(amounts) == 1 else None
        rows.append(row)
    return pd.DataFrame(rows).reset_index(drop=True)


@lru_cache(maxsize=1)
def _release_records() -> pd.DataFrame:
    if not RELEASES_PATH.is_file():
        return pd.DataFrame(columns=["spp_series", "academic_year", "total_released_inr", "source_pdf", "page_number"])
    return pd.read_csv(RELEASES_PATH, low_memory=False)


def _filter_period(frame: pd.DataFrame, query: str) -> Tuple[pd.DataFrame, List[str], Optional[str]]:
    years = _extract_year_filters(query)
    series_match = re.search(r"\b(4[0-9])(?:(S)|(TH))?\b", query, re.I)
    series = (
        f"{series_match.group(1)}S" if series_match and series_match.group(2)
        else series_match.group(1) if series_match
        else None
    )
    filtered = frame.copy()
    if years and "academic_year" in filtered.columns:
        filtered = filtered[filtered["academic_year"].isin(years)]
    if series and "spp_series" in filtered.columns:
        filtered = filtered[filtered["spp_series"].astype(str).str.upper() == series.upper()]
    return filtered, years, series


def _clean(value: Any) -> Any:
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def _records(frame: pd.DataFrame, fields: Iterable[str]) -> List[Dict[str, Any]]:
    available = [field for field in fields if field in frame.columns]
    return [
        {key: _clean(value) for key, value in row.items()}
        for row in frame[available].to_dict(orient="records")
    ]


def _project_sources(frame: pd.DataFrame, limit: int = 12) -> List[Dict[str, Any]]:
    columns = ["source_pdf", "page_number", "spp_series", "academic_year"]
    if not set(columns[:2]).issubset(frame.columns):
        return []
    source_frame = frame.copy()
    if "sanctioned_page_number" in source_frame:
        source_frame["page_number"] = source_frame["sanctioned_page_number"].fillna(
            source_frame["page_number"]
        )
    selected = source_frame[columns].dropna(subset=["source_pdf", "page_number"]).drop_duplicates()
    key_columns = [column for column in ("spp_series", "college_name") if column in frame.columns]
    prioritized = []
    if key_columns:
        keyed_columns = list(dict.fromkeys(key_columns + columns))
        keyed = source_frame[keyed_columns].dropna(subset=["source_pdf", "page_number"]).drop_duplicates()
        prioritized = [group.iloc[0] for _, group in keyed.groupby(key_columns, dropna=False, sort=False)]
    seen = {(str(row["source_pdf"]), row["page_number"]) for row in prioritized}
    prioritized.extend(
        row for _, row in selected.iterrows()
        if (str(row["source_pdf"]), row["page_number"]) not in seen
    )
    return [
        {
            "source_pdf": str(row["source_pdf"]),
            "page_number": int(row["page_number"]),
            "spp_series": _clean(row.get("spp_series")),
            "academic_year": _clean(row.get("academic_year")),
            "kind": "KSCST project record",
        }
        for row in prioritized[:limit]
    ]


def _release_sources(frame: pd.DataFrame, limit: int = 12) -> List[Dict[str, Any]]:
    if frame.empty:
        return []
    selected = frame[["source_pdf", "page_number", "spp_series", "academic_year"]].dropna(
        subset=["source_pdf", "page_number"]
    ).drop_duplicates()
    prioritized = [
        group.iloc[0]
        for _, group in selected.groupby(["spp_series", "academic_year"], dropna=False, sort=False)
    ]
    seen = {(str(row["source_pdf"]), row["page_number"]) for row in prioritized}
    prioritized.extend(
        row for _, row in selected.iterrows()
        if (str(row["source_pdf"]), row["page_number"]) not in seen
    )
    return [
        {
            "source_pdf": str(row["source_pdf"]),
            "page_number": int(row["page_number"]),
            "spp_series": _clean(row.get("spp_series")),
            "academic_year": _clean(row.get("academic_year")),
            "kind": "KSCST release record",
        }
        for row in prioritized[:limit]
    ]


def _chart(
    chart_type: str,
    title: str,
    labels: List[str],
    series: List[Dict[str, Any]],
    *,
    y_label: str = "Amount (INR)",
) -> Dict[str, Any]:
    chart_series = [
        {"name": item["name"], "data": [_clean(value) for value in item["data"]]}
        for item in series
    ]
    return {
        "type": chart_type,
        "title": title,
        "x": labels,
        "y": chart_series[0]["data"] if chart_series else [],
        "series": chart_series,
        "x_label": "SPP series / category",
        "y_label": y_label,
        "unit": "INR",
    }


def generate_funding_chart(
    chart_type: str,
    title: str,
    labels: List[str],
    series: List[Dict[str, Any]],
    *,
    y_label: str = "Amount (INR)",
) -> Dict[str, Any]:
    """Create the stable JSON chart contract consumed by the React renderer."""
    return _chart(chart_type, title, labels, series, y_label=y_label)


def _result(
    query: str,
    tool: str,
    answer: str,
    *,
    analytics: Optional[Dict[str, Any]] = None,
    chart: Optional[Dict[str, Any]] = None,
    sources: Optional[List[Dict[str, Any]]] = None,
    verified: bool = True,
    partial_data: bool = False,
    success: bool = True,
    filters: Optional[Dict[str, Any]] = None,
    rag_status: str = "pending",
) -> Dict[str, Any]:
    return {
        "query": query,
        "success": success,
        "status": "ok" if success else "no_match",
        "verified": verified,
        "partial_data": partial_data,
        "tool_used": tool,
        "filters": filters or {},
        "analytics": analytics or {},
        "chart": chart,
        "sources": sources or [],
        "citations": sources or [],
        "rag_status": rag_status,
        "llm_status": "not_used_for_numeric_analysis",
        "model": "FundScope data tools",
        "answer": answer,
    }


def _college_totals(frame: pd.DataFrame) -> pd.DataFrame:
    mapped = frame[frame["college_name"].fillna("").ne("Unmapped College") & frame["college_name"].notna()]
    totals = mapped.groupby("college_name", as_index=False).agg(
        district=("district", "first"),
        project_refs=("project_ref", "count"),
        amount_records=("sanctioned_amount", "count"),
        sanctioned_total_inr=("sanctioned_amount", "sum"),
    )
    return totals.sort_values(
        ["sanctioned_total_inr", "project_refs"], ascending=[False, False]
    )


def calculate_funding_totals(query: str) -> Dict[str, Any]:
    projects, year_filters, series_filter = _filter_period(_project_records(), query)
    releases, _, _ = _filter_period(_release_records(), query)
    if projects.empty and releases.empty:
        return _result(
            query, "calculate_funding_totals", NO_DATA_ANSWER, success=False, verified=False,
            filters={"academic_year": year_filters, "spp_series": series_filter},
        )
    sanctioned_records = int(projects["sanctioned_amount"].notna().sum())
    sanctioned_total = (
        float(projects["sanctioned_amount"].dropna().sum())
        if sanctioned_records
        else None
    )
    released_records = int(releases["total_released_inr"].notna().sum()) if not releases.empty else 0
    released_total = (
        float(releases["total_released_inr"].dropna().sum())
        if released_records
        else None
    )
    release_series = (
        sorted(releases["spp_series"].dropna().astype(str).unique().tolist())
        if not releases.empty
        else []
    )
    overview = {
        "project_records": int(len(projects)),
        "sanctioned_total_inr": sanctioned_total,
        "sanctioned_records": sanctioned_records,
        "sanctioned_missing_records": int(projects["sanctioned_amount"].isna().sum()),
        "released_total_inr": released_total,
        "released_records": released_records,
        "released_series": release_series,
        "academic_year_filters": year_filters,
        "series_filter": series_filter,
    }
    if re.search(r"\breleased\b", query, re.I) and not re.search(r"\bsanctioned\b", query, re.I):
        if released_total is None:
            return _result(query, "calculate_funding_totals", NO_DATA_ANSWER, success=False, verified=False, analytics=overview)
        answer = (
            f"Verified released amount in the available release records: {_format_inr(released_total)}. "
            f"Those records cover {', '.join(release_series)} only; this is not a complete all-series release total."
        )
    elif re.search(r"\bsanctioned\b", query, re.I) and not re.search(r"\breleased\b", query, re.I):
        if sanctioned_records == 0:
            return _result(
                query, "calculate_funding_totals", NO_DATA_ANSWER,
                success=False, verified=False, analytics=overview,
                filters={"academic_year": year_filters, "spp_series": series_filter},
            )
        answer = (
            f"Verified sanctioned amount in extracted project records: {_format_inr(sanctioned_total)} "
            f"({sanctioned_records:,} of {overview['project_records']:,} projects). "
            f"{overview['sanctioned_missing_records']:,} projects have no parsed sanctioned amount."
        )
    else:
        sanctioned_text = (
            f"{_format_inr(sanctioned_total)} ({sanctioned_records:,} of {len(projects):,} projects)"
            if sanctioned_records else "not available"
        )
        answer = (
            f"Verified sanctioned amount: {sanctioned_text}. "
            f"Recorded released amount: {_format_inr(released_total) if released_total is not None else 'not available'} "
            f"for {', '.join(release_series) if release_series else 'no series'}. "
            "Sanctioned and released figures come from separate source records and have different coverage."
        )
    source_rows = projects[projects["sanctioned_amount"].notna()]
    sources = _project_sources(source_rows, 8) + _release_sources(releases, 8)
    return _result(
        query,
        "calculate_funding_totals",
        answer,
        analytics=overview,
        sources=sources,
        partial_data=overview["sanctioned_missing_records"] > 0 or len(release_series) < 10,
        filters={"academic_year": year_filters, "spp_series": series_filter},
    )


def analyze_yearly_trends(query: str) -> Dict[str, Any]:
    projects, year_filters, series_filter = _filter_period(_project_records(), query)
    releases, _, _ = _filter_period(_release_records(), query)
    if projects.empty:
        return _result(query, "analyze_yearly_trends", NO_DATA_ANSWER, success=False, verified=False)
    project_rows = projects.groupby(["spp_series", "academic_year"], as_index=False).agg(
        project_refs=("project_ref", "count"),
        sanctioned_records=("sanctioned_amount", "count"),
        sanctioned_total_inr=("sanctioned_amount", lambda values: values.sum(min_count=1)),
        missing_sanctioned=("sanctioned_amount", lambda values: int(values.isna().sum())),
    )
    if releases.empty:
        release_rows = pd.DataFrame(columns=["spp_series", "academic_year", "released_total_inr", "released_records"])
    else:
        release_rows = releases.groupby(["spp_series", "academic_year"], as_index=False).agg(
            released_total_inr=("total_released_inr", "sum"),
            released_records=("total_released_inr", "count"),
        )
    table = project_rows.merge(release_rows, how="left", on=["spp_series", "academic_year"])
    table = table.sort_values(["academic_year", "spp_series"])
    rows = []
    for row in table.to_dict(orient="records"):
        rows.append({
            "spp_series": row["spp_series"],
            "academic_year": row["academic_year"],
            "project_refs": int(row["project_refs"]),
            "sanctioned_records": int(row["sanctioned_records"]),
            "missing_sanctioned": int(row["missing_sanctioned"]),
            "sanctioned_total_inr": float(row["sanctioned_total_inr"]) if row["sanctioned_records"] else None,
            "released_records": int(row["released_records"]) if pd.notna(row.get("released_records")) else 0,
            "released_total_inr": float(row["released_total_inr"]) if pd.notna(row.get("released_total_inr")) else None,
        })
    sources = _project_sources(projects, 8) + _release_sources(releases, 8)
    labels = [row["spp_series"] for row in rows]
    chart = generate_funding_chart(
        "bar",
        "Year-wise KSCST SPP Funding",
        labels,
        [
            {"name": "Sanctioned", "data": [row["sanctioned_total_inr"] for row in rows]},
            {"name": "Released", "data": [row["released_total_inr"] for row in rows]},
        ],
    )
    available_releases = sorted(releases["spp_series"].dropna().astype(str).unique().tolist()) if not releases.empty else []
    sanctioned_records = int(projects["sanctioned_amount"].notna().sum())
    sanctioned_total = (
        float(projects["sanctioned_amount"].dropna().sum())
        if sanctioned_records
        else None
    )
    sanctioned_summary = (
        "Not available"
        if sanctioned_records == 0
        else f"{_format_inr(sanctioned_total)} ({sanctioned_records:,} of {len(projects):,} projects)"
        if sanctioned_records < len(projects)
        else _format_inr(sanctioned_total)
    )
    released_total = float(releases["total_released_inr"].dropna().sum()) if not releases.empty else None
    answer = (
        f"Year-wise values are calculated from extracted KSCST records. Total sanctioned: {sanctioned_summary}. "
        f"Release entries are available for {', '.join(available_releases) if available_releases else 'no series'}; "
        "missing series values are left blank, not treated as zero."
    )
    return _result(
        query,
        "analyze_yearly_trends",
        answer,
        analytics={
            "rows": rows,
            "total_sanctioned_inr": sanctioned_total,
            "total_released_inr": released_total,
            "release_series": available_releases,
        },
        chart=chart,
        sources=sources,
        partial_data=any(row["sanctioned_records"] < row["project_refs"] for row in rows) or len(available_releases) < len(rows),
        filters={"academic_year": year_filters, "spp_series": series_filter},
    )


def analyze_department_funding(query: str) -> Dict[str, Any]:
    from backend.analytics import DEPT_ALIASES, _norm_text, query_college_funding

    frame, year_filters, series_filter = _filter_period(_project_records(), query)
    college_name = None
    col_res = query_college_funding(query)
    if col_res.get("status") == "ok":
        college_name = col_res["college_name"]
        target_norm = _norm_text(college_name)
        frame = frame[frame["college_name"].fillna("").apply(_norm_text) == target_norm]
    elif col_res.get("status") == "ambiguous":
        return _result(query, "analyze_department_funding", col_res["message"], success=False, verified=False)
    elif col_res.get("status") == "no_match" and re.search(r"\b(institute|college|university)\b", query, re.I):
        return _result(query, "analyze_department_funding", col_res["message"], success=False, verified=False)

    matched_departments = [
        code for code, aliases in DEPT_ALIASES.items()
        if any(re.search(rf"\b{re.escape(alias)}\b", query, re.I) for alias in aliases)
    ]
    if matched_departments and not college_name:
        frame = frame[frame["department"].isin(matched_departments)]
    if frame.empty:
        return _result(query, "analyze_department_funding", NO_DATA_ANSWER, success=False, verified=False)
    grouped = frame.groupby("department", dropna=False, as_index=False).agg(
        project_refs=("project_ref", "count"),
        amount_records=("sanctioned_amount", "count"),
        sanctioned_total_inr=("sanctioned_amount", "sum"),
    )
    grouped["department"] = grouped["department"].fillna("Not recorded")
    grouped = grouped[grouped["amount_records"].gt(0)]
    grouped = grouped.sort_values(["sanctioned_total_inr", "project_refs"], ascending=[False, False])
    rows = _records(grouped.head(10), ["department", "project_refs", "amount_records", "sanctioned_total_inr"])
    if not rows:
        return _result(query, "analyze_department_funding", NO_DATA_ANSWER, success=False, verified=False)
    leader = rows[0]
    chart_type = "pie" if re.search(r"\b(pie|distribution|share|proportion)\b", query, re.I) else "bar"
    chart = generate_funding_chart(
        chart_type,
        "Sanctioned Funding Distribution by Department" if chart_type == "pie" else "Sanctioned Funding by Department",
        [row["department"] for row in rows],
        [{"name": "Sanctioned", "data": [row["sanctioned_total_inr"] for row in rows]}],
        y_label="Sanctioned amount (INR)",
    )
    source_frame = frame[frame["department"].isin([row["department"] for row in rows])]
    prefix = f"{college_name} — " if college_name else ""
    answer = (
        f"{prefix}Highest verified sanctioned funding by department: {leader['department']} "
        f"({_format_inr(leader['sanctioned_total_inr'])}). "
        f"Total: {_format_inr(float(frame['sanctioned_amount'].dropna().sum()))} across {len(frame):,} projects "
        f"({int(frame['sanctioned_amount'].isna().sum()):,} without parsed amount)."
    )
    return _result(
        query,
        "analyze_department_funding",
        answer,
        analytics={"rows": rows, "year_filters": year_filters, "department_filters": matched_departments},
        chart=chart,
        sources=_project_sources(source_frame, 12),
        partial_data=bool(frame["sanctioned_amount"].isna().any()),
        filters={"academic_year": year_filters, "spp_series": series_filter, "department": matched_departments},
    )


def search_college_funding(query: str) -> Dict[str, Any]:
    analysis = query_college_funding(query)
    if analysis.get("status") != "ok":
        answer = analysis.get("message") if analysis.get("status") == "ambiguous" else NO_DATA_ANSWER
        return _result(
            query,
            "search_college_funding",
            answer,
            analytics=analysis,
            sources=_project_sources(_project_records().head(0)),
            verified=False,
            success=False,
            filters={"academic_year": analysis.get("year_filters", [])},
        )
    rows = analysis.get("year_wise_breakup", [])
    chart = generate_funding_chart(
        "line",
        f"Sanctioned Funding by Year — {analysis['college_name']}",
        [row["spp_series"] for row in rows],
        [{"name": "Sanctioned", "data": [row["sanctioned_inr"] if row["project_count"] > row["missing_amount_count"] else None for row in rows]}],
    )
    project_frame = _project_records()
    college_names = analysis.get("college_names") or [analysis["college_name"]]
    matching = project_frame[project_frame["college_name"].isin(college_names)]
    years = analysis.get("year_filters") or []
    series = analysis.get("series_filter")
    if years:
        matching = matching[matching["academic_year"].isin(years)]
    if series:
        matching = matching[matching["spp_series"].astype(str).str.upper() == series.upper()]
    answer = (
        f"{analysis['college_name']}: {_format_inr(analysis['total_sanctioned_inr'])} in verified sanctioned amounts "
        f"across {analysis['total_projects']:,} project records. "
        f"{analysis['projects_with_amount']:,} have an amount; {analysis['projects_without_amount']:,} do not."
    )
    return _result(
        query,
        "search_college_funding",
        answer,
        analytics=analysis,
        chart=chart if len(rows) > 1 else None,
        sources=_project_sources(matching, 12),
        partial_data=analysis["projects_without_amount"] > 0,
        filters={"college": analysis["college_name"], "academic_year": years, "spp_series": series},
    )


def _top_college_rows(frame: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    return _college_totals(frame).query("amount_records > 0").head(limit)


def _named_colleges(query: str) -> List[Dict[str, Any]]:
    if not re.search(r"\b(?:and|vs\.?|versus|compared with)\b", query, re.I):
        return []
    candidates = []
    for segment in re.split(r"\b(?:and|vs\.?|versus|compared with)\b", query, flags=re.I):
        result = query_college_funding(segment)
        if result.get("status") == "ok" and result.get("college_name"):
            if result["college_name"] not in [item["college_name"] for item in candidates]:
                candidates.append(result)
    return candidates[:5] if len(candidates) >= 2 else []


def compare_college_funding(query: str) -> Dict[str, Any]:
    projects, year_filters, series_filter = _filter_period(_project_records(), query)
    named_results = _named_colleges(query)
    if named_results:
        names = [item["college_name"] for item in named_results]
        top = _college_totals(projects)
        top = top[top["college_name"].isin(names) & top["amount_records"].gt(0)]
        rows = _records(top, ["college_name", "project_refs", "amount_records", "sanctioned_total_inr"])
        source_frame = projects[projects["college_name"].isin([row["college_name"] for row in rows])]
        title = "College Funding Comparison"
        comparisons = "; ".join(
            f"{row['college_name']}: {_format_inr(row['sanctioned_total_inr'])} "
            f"({row['amount_records']:,} of {row['project_refs']:,} projects)"
            for row in rows
        )
        summary = f"Compared the named colleges using verified sanctioned amounts: {comparisons}"
    else:
        top = _top_college_rows(projects)
        rows = _records(top, ["college_name", "project_refs", "amount_records", "sanctioned_total_inr"])
        source_frame = projects[projects["college_name"].isin([row["college_name"] for row in rows])]
        title = "Top Colleges by Verified Sanctioned Funding"
        leader = rows[0] if rows else None
        summary = (
            f"Highest verified sanctioned total: {leader['college_name']} "
            f"({_format_inr(leader['sanctioned_total_inr'])}, {leader['amount_records']:,} of "
            f"{leader['project_refs']:,} projects). No specific college pair was identified, "
            "so the chart ranks the top colleges by verified sanctioned totals"
            if leader else "No specific college pair was identified"
        )
    if not rows:
        return _result(query, "compare_college_funding", NO_DATA_ANSWER, success=False, verified=False)
    chart = generate_funding_chart(
        "bar",
        title,
        [row["college_name"] for row in rows],
        [{"name": "Sanctioned", "data": [row["sanctioned_total_inr"] for row in rows]}],
        y_label="Sanctioned amount (INR)",
    )
    return _result(
        query,
        "compare_college_funding",
        summary + ". Totals exclude projects with missing amounts.",
        analytics={"rows": rows, "year_filters": year_filters},
        chart=chart,
        sources=_project_sources(source_frame, 12),
        partial_data=bool(source_frame["sanctioned_amount"].isna().any()),
        filters={"academic_year": year_filters, "spp_series": series_filter},
    )


def search_project_funding(query: str, *, limit: int = 10) -> Dict[str, Any]:
    projects = _project_records()
    frame, year_filters, series_filter = _filter_period(projects, query)
    query_terms = [
        word for word in _norm_text(query).split()
        if word not in _QUERY_STOPWORDS and not word.isdigit()
    ]
    if query_terms and not re.search(r"\b(top|highest|funded|projects?|year|trend)\b", query, re.I):
        searchable = (
            frame["project_ref"].fillna("").astype(str)
            + " " + frame["college_name"].fillna("").astype(str)
            + " " + frame["department"].fillna("").astype(str)
            + " " + frame["raw_context"].fillna("").astype(str)
        ).str.lower()
        for term in query_terms:
            frame = frame[searchable.loc[frame.index].str.contains(re.escape(term), na=False)]
            searchable = searchable.loc[frame.index]
    filtered_records = frame
    frame = frame[frame["sanctioned_amount"].notna()].sort_values(
        "sanctioned_amount", ascending=False
    ).head(limit)
    if frame.empty:
        return _result(
            query,
            "search_project_funding",
            NO_DATA_ANSWER,
            analytics={"year_filters": year_filters, "series_filter": series_filter, "rows": []},
            success=False,
            verified=False,
            filters={"academic_year": year_filters, "spp_series": series_filter},
        )
    fields = [
        "project_ref", "college_name", "district", "department", "spp_series",
        "academic_year", "sanctioned_amount", "source_pdf", "page_number",
    ]
    rows = _records(frame, fields)
    chart = generate_funding_chart(
        "bar",
        "Top Funded KSCST SPP Projects",
        [row["project_ref"] for row in rows],
        [{"name": "Sanctioned", "data": [row["sanctioned_amount"] for row in rows]}],
        y_label="Sanctioned amount (INR)",
    )
    scope = f" in {', '.join(year_filters)}" if year_filters else ""
    highlights = "; ".join(
        f"{row['project_ref']} ({row['college_name']}): {_format_inr(row['sanctioned_amount'])}"
        for row in rows[:3]
    )
    answer = (
        f"Showing {len(rows)} project records with a parsed sanctioned amount{scope}. "
        f"Highest entries: {highlights}. Records with missing amounts are excluded from this ranking."
    )
    return _result(
        query,
        "search_project_funding",
        answer,
        analytics={"rows": rows, "year_filters": year_filters, "series_filter": series_filter},
        chart=chart,
        sources=_project_sources(frame, 12),
        partial_data=bool(filtered_records["sanctioned_amount"].isna().any()),
        filters={"academic_year": year_filters, "spp_series": series_filter},
    )


def search_funding_records(query: str) -> Dict[str, Any]:
    frame, years, series_filter = _filter_period(_project_records(), query)
    tokens = [word for word in _norm_text(query).split() if word not in _QUERY_STOPWORDS and len(word) > 2]
    if tokens:
        searchable = (
            frame["project_ref"].fillna("").astype(str)
            + " " + frame["college_name"].fillna("").astype(str)
            + " " + frame["department"].fillna("").astype(str)
            + " " + frame["raw_context"].fillna("").astype(str)
        ).str.lower()
        mask = pd.Series(False, index=frame.index)
        for token in tokens:
            mask |= searchable.str.contains(re.escape(token), na=False)
        frame = frame[mask]
    if frame.empty:
        return _result(query, "search_funding_records", NO_DATA_ANSWER, success=False, verified=False)
    frame = frame.head(10)
    rows = _records(frame, [
        "project_ref", "college_name", "department", "spp_series", "academic_year",
        "sanctioned_amount", "source_pdf", "page_number",
    ])
    return _result(
        query,
        "search_funding_records",
        f"Found {len(rows)} matching processed project records. Missing amount fields remain unavailable.",
        analytics={"rows": rows, "year_filters": years, "series_filter": series_filter},
        sources=_project_sources(frame, 12),
        partial_data=bool(frame["sanctioned_amount"].isna().any()),
        filters={"academic_year": years, "spp_series": series_filter},
    )


def retrieve_pdf_sources(query: str) -> Dict[str, Any]:
    from backend.rag import search_chunks

    return search_chunks(query, top_k=5)


def _top_colleges(query: str) -> Dict[str, Any]:
    projects = _project_records()
    top = _top_college_rows(projects)
    rows = _records(top, ["college_name", "district", "project_refs", "amount_records", "sanctioned_total_inr"])
    if not rows:
        return _result(query, "search_college_funding", NO_DATA_ANSWER, success=False, verified=False)
    chart = generate_funding_chart(
        "bar",
        "Top 10 Colleges by Verified Sanctioned Funding",
        [row["college_name"] for row in rows],
        [{"name": "Sanctioned", "data": [row["sanctioned_total_inr"] for row in rows]}],
        y_label="Sanctioned amount (INR)",
    )
    winner = rows[0]
    answer = (
        f"Highest verified sanctioned total: {winner['college_name']} ({_format_inr(winner['sanctioned_total_inr'])}). "
        "This ranking excludes missing amounts; it is not a complete historical total."
    )
    return _result(
        query,
        "search_college_funding",
        answer,
        analytics={"rows": rows},
        chart=chart,
        sources=_project_sources(projects[projects["college_name"].isin([row["college_name"] for row in rows])], 12),
        partial_data=bool(projects["sanctioned_amount"].isna().any()),
    )


def _latest_records(query: str) -> Dict[str, Any]:
    projects = _project_records()
    years = projects["academic_year"].dropna().astype(str).unique().tolist()
    if not years:
        return _result(query, "search_funding_records", NO_DATA_ANSWER, success=False, verified=False)
    latest = max(years, key=lambda value: tuple(int(part) for part in re.findall(r"\d+", value)))
    frame = projects[projects["academic_year"].astype(str) == latest].sort_values(
        ["sanctioned_amount", "project_ref"], ascending=[False, True], na_position="last"
    ).head(10)
    rows = _records(frame, [
        "project_ref", "college_name", "department", "spp_series", "academic_year",
        "sanctioned_amount", "source_pdf", "page_number",
    ])
    return _result(
        query,
        "search_funding_records",
        f"Latest processed academic year: {latest}. Showing up to 10 records from that year; missing sanctioned amounts are not inferred.",
        analytics={"academic_year": latest, "rows": rows},
        sources=_project_sources(frame, 12),
        partial_data=bool(frame["sanctioned_amount"].isna().any()),
        filters={"academic_year": [latest]},
    )


def _route_tool(query: str) -> Tuple[str, Any]:
    lowered = query.lower()
    if re.search(r"\b(year[- ]wise|yearly|trend|trends)\b", lowered):
        return "analyze_yearly_trends", analyze_yearly_trends
    if re.search(r"\b(compare|comparison|vs|versus)\b", lowered) and re.search(r"\b(sanctioned|released)\b", lowered):
        return "compare_sanctioned_released", analyze_yearly_trends
    if re.search(r"\b(compare|comparison)\b", lowered) and re.search(r"\b(colleges?|college-wise)\b", lowered):
        return "compare_college_funding", compare_college_funding
    if re.search(r"\b(top\s*10|top ten|highest|most funded)\b", lowered) and re.search(r"\bprojects?\b", lowered):
        return "search_project_funding", search_project_funding
    if re.search(r"\b(departments?|branches|department-wise|branch-wise)\b", lowered):
        return "analyze_department_funding", analyze_department_funding
    if re.search(r"\b(highest|top\s*10|top ten|most funded|ranking)\b", lowered) and re.search(r"\bcollege\b", lowered):
        return "search_college_funding", _top_colleges
    if re.search(r"\bcollege\b|\b(institute|university|campus)\b", lowered):
        return "search_college_funding", search_college_funding
    if re.search(r"\b(total|overall|how much)\b", lowered) and re.search(r"\b(sanctioned|released|funding|amount)\b", lowered):
        return "calculate_funding_totals", calculate_funding_totals
    if re.search(r"\b(latest|most recent)\b", lowered):
        return "search_funding_records", _latest_records
    if re.search(r"\bprojects?\b|\bproject[- ]wise\b", lowered):
        return "search_project_funding", search_project_funding
    if re.search(r"\b(college|institute|university|campus)\b", lowered):
        return "search_college_funding", search_college_funding
    return "search_funding_records", None


def _merge_sources(*groups: List[Dict[str, Any]], limit: int = 16) -> List[Dict[str, Any]]:
    collected: Dict[Tuple[str, Any], Dict[str, Any]] = {}
    for group in groups:
        for source in group:
            key = (str(source.get("source_pdf", "")), source.get("page_number"))
            if not key[0] or key[1] is None:
                continue
            if key not in collected or (source.get("excerpt") and not collected[key].get("excerpt")):
                collected[key] = source
    return list(collected.values())[:limit]


def run_funding_agent(query: str) -> Dict[str, Any]:
    """Select and run one data tool, then attach PDF chunk evidence and citations."""
    question = query.strip()
    if not question:
        return _result(question, "none", NO_DATA_ANSWER, success=False, verified=False)
    tool_name, tool = _route_tool(question)
    if tool_name == "compare_sanctioned_released":
        result = calculate_funding_totals(question)
        trend = analyze_yearly_trends(question)
        result["tool_used"] = tool_name
        result["chart"] = trend.get("chart")
        result["analytics"]["series"] = trend.get("analytics", {}).get("rows", [])
        result["sources"] = _merge_sources(result.get("sources", []), trend.get("sources", []))
        result["citations"] = result["sources"]
    elif tool is None:
        result = search_funding_records(question)
    elif tool_name == "search_project_funding":
        result = tool(question, limit=10)
    else:
        result = tool(question)

    try:
        retrieval = retrieve_pdf_sources(question)
    except (FileNotFoundError, ImportError, OSError, RuntimeError, ValueError) as exc:
        retrieval = {
            "status": "error",
            "results": [],
            "message": f"PDF retrieval is unavailable ({type(exc).__name__}).",
        }
    rag_sources = [
        {
            "source_pdf": item.get("source_pdf"),
            "page_number": item.get("page_number"),
            "spp_series": item.get("spp_series"),
            "academic_year": item.get("academic_year"),
            "excerpt": item.get("text", "")[:700],
            "kind": "Retrieved PDF chunk",
        }
        for item in retrieval.get("results", [])
    ]
    all_sources = _merge_sources(result.get("sources", []), rag_sources)
    result["sources"] = all_sources
    result["citations"] = all_sources
    result["rag_status"] = retrieval.get("status", "unknown")
    result["retrieval_message"] = retrieval.get("message")
    result["series_filter"] = ", ".join(result.get("filters", {}).get("academic_year", [])) or "40S–49S"
    return result
