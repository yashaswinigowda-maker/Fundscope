"""FundScope – KSCST college funding analytics dashboard."""
from io import BytesIO
import html
from pathlib import Path
import re

import pandas as pd
import streamlit as st

from backend.analytics import answer_structured_query, query_department_funding

st.set_page_config(
    page_title="FundScope – KSCST College Funding Analytics",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parent
PROCESSED_DIR = ROOT / "data" / "processed"
PROJ_CSV = PROCESSED_DIR / "projects_extracted.csv"
INV_CSV = PROCESSED_DIR / "pdf_inventory.csv"
RELEASE_CSV = PROCESSED_DIR / "college_releases_all.csv"

YEAR_COLUMN = "academic_year"
SERIES_COLUMN = "spp_series"
SUGGESTED_QUESTIONS = [
    "Which college received the highest funding?",
    "Which department has the highest funding?",
    "Compare sanctioned vs released funding",
]
NAV_ICONS = {
    "Dashboard": "dashboard",
    "Funding Analytics": "query_stats",
    "College Insights": "school",
    "AI Assistant": "smart_toy",
    "Reports": "description",
    "About": "info",
}


@st.cache_data(show_spinner=False)
def load_projects() -> pd.DataFrame:
    return pd.read_csv(PROJ_CSV)


@st.cache_data(show_spinner=False)
def load_inventory() -> pd.DataFrame:
    return pd.read_csv(INV_CSV)


@st.cache_data(show_spinner=False)
def load_releases() -> pd.DataFrame:
    if not RELEASE_CSV.exists():
        return pd.DataFrame(
            columns=[
                SERIES_COLUMN,
                YEAR_COLUMN,
                "total_released_inr",
                "source_pdf",
                "page_number",
            ]
        )
    release_df = pd.read_csv(RELEASE_CSV)
    required = {
        SERIES_COLUMN,
        YEAR_COLUMN,
        "total_released_inr",
        "source_pdf",
        "page_number",
    }
    missing = required.difference(release_df.columns)
    if missing:
        raise ValueError(
            f"Release dataset is missing required columns: {', '.join(sorted(missing))}"
        )
    release_df["total_released_inr"] = pd.to_numeric(
        release_df["total_released_inr"], errors="coerce"
    )
    return release_df


def _flag_count(values: pd.Series) -> int:
    return int(
        values.fillna(False)
        .astype(str)
        .str.strip()
        .str.lower()
        .isin({"true", "1", "yes"})
        .sum()
    )


def _format_inr(value: float) -> str:
    rounded = str(abs(int(round(value))))
    if len(rounded) > 3:
        rest, last = rounded[:-3], rounded[-3:]
        groups = []
        while rest:
            groups.append(rest[-2:])
            rest = rest[:-2]
        rounded = ",".join(reversed(groups)) + "," + last
    sign = "-" if value < 0 else ""
    return f"{sign}₹{rounded}"


def _filtered_projects(
    projects: pd.DataFrame,
    years: list[str],
    series: list[str],
    query: str,
) -> pd.DataFrame:
    filtered = projects.copy()
    if years:
        filtered = filtered[filtered[YEAR_COLUMN].isin(years)]
    if series:
        filtered = filtered[filtered[SERIES_COLUMN].isin(series)]
    if query.strip():
        searchable_columns = [
            "college_name",
            "district",
            "department",
            "project_ref",
            "source_pdf",
        ]
        query_mask = pd.Series(False, index=filtered.index)
        for column in searchable_columns:
            query_mask |= filtered[column].fillna("").astype(str).str.contains(
                query.strip(), case=False, regex=False
            )
        filtered = filtered[query_mask]
    return filtered


def _filtered_releases(
    releases: pd.DataFrame,
    years: list[str],
    series: list[str],
) -> pd.DataFrame:
    filtered = releases.copy()
    if years:
        filtered = filtered[filtered[YEAR_COLUMN].isin(years)]
    if series:
        filtered = filtered[filtered[SERIES_COLUMN].isin(series)]
    return filtered


def _grouped_projects(projects: pd.DataFrame, column: str) -> pd.DataFrame:
    if projects.empty:
        return pd.DataFrame(
            columns=[column, "project_refs", "amount_records", "sanctioned_total_inr"]
        )
    return (
        projects.groupby(column, dropna=False, as_index=False)
        .agg(
            project_refs=("project_ref", "count"),
            amount_records=("sanctioned_amount", "count"),
            sanctioned_total_inr=(
                "sanctioned_amount",
                lambda amounts: amounts.sum(min_count=1),
            ),
        )
        .sort_values("project_refs", ascending=False)
    )


def _yearly_funding(
    projects: pd.DataFrame,
    releases: pd.DataFrame,
) -> pd.DataFrame:
    if projects.empty:
        return pd.DataFrame(
            columns=[
                YEAR_COLUMN,
                "project_refs",
                "sanctioned_total_inr",
                "released_total_inr",
            ]
        )
    sanctioned = (
        projects.groupby(YEAR_COLUMN, as_index=False)
        .agg(
            project_refs=("project_ref", "count"),
            sanctioned_total_inr=(
                "sanctioned_amount",
                lambda amounts: amounts.sum(min_count=1),
            ),
        )
    )
    if releases.empty:
        sanctioned["released_total_inr"] = pd.NA
        return sanctioned.sort_values(YEAR_COLUMN)
    released = (
        releases.groupby(YEAR_COLUMN, as_index=False)
        .agg(released_total_inr=("total_released_inr", "sum"))
    )
    return sanctioned.merge(released, on=YEAR_COLUMN, how="left").sort_values(
        YEAR_COLUMN
    )


def _render_bar_chart(
    data: pd.DataFrame,
    category: str,
    value: str,
    *,
    alt: str,
    horizontal: bool = False,
    height: int = 340,
    monetary: bool = False,
) -> None:
    text_color = "#9FB5D5" if st.session_state.appearance == "Dark" else "#53657A"
    grid_color = "rgba(147, 177, 210, 0.13)" if st.session_state.appearance == "Dark" else "rgba(76, 105, 134, 0.15)"
    category_axis = {
        "type": "category",
        "axisLabel": {
            "color": text_color,
            "interval": 0,
            "rotate": 0 if horizontal else 22,
        },
        "axisLine": {"lineStyle": {"color": grid_color}},
    }
    value_axis = {
        "type": "value",
        "name": "INR" if monetary else "",
        "axisLabel": {
            "color": text_color,
            "formatter": "compact" if monetary else "{value}",
        },
        "splitLine": {"lineStyle": {"color": grid_color}},
    }
    options = {
        "animationDuration": 650,
        "animationEasing": "cubicOut",
        "color": ["#149EFF"],
        "textStyle": {"color": text_color},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": 56, "right": 24, "top": 26, "bottom": 58, "containLabel": True},
        "dataset": {"source": data[[category, value]].reset_index(drop=True)},
        "xAxis": value_axis if horizontal else category_axis,
        "yAxis": category_axis if horizontal else value_axis,
        "series": [
            {
                "type": "bar",
                "encode": {
                    "x": value if horizontal else category,
                    "y": category if horizontal else value,
                },
                "barMaxWidth": 28,
            }
        ],
    }
    st.echarts_chart(options, height=height, alt=alt)


def _render_year_comparison(data: pd.DataFrame, height: int = 360) -> None:
    text_color = "#9FB5D5" if st.session_state.appearance == "Dark" else "#53657A"
    grid_color = "rgba(147, 177, 210, 0.13)" if st.session_state.appearance == "Dark" else "rgba(76, 105, 134, 0.15)"
    chart_data = data[
        [YEAR_COLUMN, "sanctioned_total_inr", "released_total_inr"]
    ].copy()
    chart_data[YEAR_COLUMN] = chart_data[YEAR_COLUMN].astype(str)
    options = {
        "animationDuration": 700,
        "animationEasing": "cubicOut",
        "color": ["#168FFF", "#13D0B2"],
        "textStyle": {"color": text_color},
        "legend": {"top": 0, "textStyle": {"color": text_color}},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": 64, "right": 22, "top": 48, "bottom": 54, "containLabel": True},
        "dataset": {"source": chart_data.reset_index(drop=True)},
        "xAxis": {
            "type": "category",
            "axisLabel": {"color": text_color, "rotate": 18},
            "axisLine": {"lineStyle": {"color": grid_color}},
        },
        "yAxis": {
            "type": "value",
            "name": "INR",
            "axisLabel": {"color": text_color, "formatter": "compact"},
            "splitLine": {"lineStyle": {"color": grid_color}},
        },
        "series": [
            {
                "type": "bar",
                "name": "Sanctioned (recorded)",
                "encode": { "x": YEAR_COLUMN, "y": "sanctioned_total_inr" },
                "barMaxWidth": 24,
            },
            {
                "type": "bar",
                "name": "Released (reported)",
                "encode": { "x": YEAR_COLUMN, "y": "released_total_inr" },
                "barMaxWidth": 24,
            },
        ],
    }
    st.echarts_chart(
        options,
        height=height,
        alt="Year-wise recorded sanctioned totals and separately reported released payments; missing release years are left blank.",
    )


def _render_donut_chart(
    data: pd.DataFrame,
    category: str,
    value: str,
    *,
    alt: str,
    height: int = 280,
) -> None:
    text_color = "#9FB5D5" if st.session_state.appearance == "Dark" else "#53657A"
    options = {
        "animationDuration": 650,
        "animationEasing": "cubicOut",
        "color": ["#149EFF", "#13D0B2", "#8B6CFF", "#39D8E9", "#FFB74D", "#F06292"],
        "textStyle": {"color": text_color},
        "tooltip": {"trigger": "item", "valueFormatter": "compact"},
        "legend": {
            "type": "scroll",
            "orient": "vertical",
            "right": 0,
            "top": "middle",
            "textStyle": {"color": text_color},
        },
        "dataset": {"source": data[[category, value]].reset_index(drop=True)},
        "series": [
            {
                "type": "pie",
                "radius": ["46%", "73%"],
                "center": ["35%", "50%"],
                "encode": {"itemName": category, "value": value},
                "label": {"show": False},
                "labelLine": {"show": False},
            }
        ],
    }
    st.echarts_chart(options, height=height, alt=alt)


def _ranking_table(data: pd.DataFrame) -> str:
    rows = []
    for row in data.itertuples(index=False):
        rows.append(
            "<tr>"
            f"<td>{int(row.rank)}</td>"
            f"<td>{html.escape(str(row.college_name))}</td>"
            f"<td>{int(row.project_refs):,}</td>"
            f"<td>{_format_inr(float(row.sanctioned_total_inr))}</td>"
            "</tr>"
        )
    return (
        '<table class="fs-ranking-table">'
        "<thead><tr><th>#</th><th>College</th><th>Projects</th><th>Sanctioned</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _citation_lines(citations: list[dict]) -> list[str]:
    lines = []
    seen = set()
    for citation in citations:
        source = str(citation.get("source_pdf", "")).strip()
        page = citation.get("page_number")
        key = (source, page)
        if source and key not in seen:
            seen.add(key)
            lines.append(f"- `{source}` — page {page}")
    return lines


def _assistant_response(
    query: str,
    projects: pd.DataFrame,
    releases: pd.DataFrame,
) -> dict:
    normalized_query = query.strip()
    if re.search(r"\b(released|release|neft)\b", normalized_query, re.IGNORECASE):
        matching_projects = projects.copy()
        matching_releases = releases.copy()
        year_matches = re.findall(r"\b20\d{2}-\d{2}\b", normalized_query)
        series_match = re.search(r"\b4[0-9]S\b", normalized_query, re.IGNORECASE)
        if year_matches:
            matching_projects = matching_projects[
                matching_projects[YEAR_COLUMN].isin(year_matches)
            ]
            matching_releases = matching_releases[
                matching_releases[YEAR_COLUMN].isin(year_matches)
            ]
        if series_match:
            selected_series = series_match.group(0).upper()
            matching_projects = matching_projects[
                matching_projects[SERIES_COLUMN].str.upper() == selected_series
            ]
            matching_releases = matching_releases[
                matching_releases[SERIES_COLUMN].str.upper() == selected_series
            ]

        sanctioned_total = float(
            matching_projects["sanctioned_amount"].dropna().sum()
        )
        released_total = float(
            matching_releases["total_released_inr"].dropna().sum()
        )
        citations = []
        if re.search(r"\bsanctioned\b", normalized_query, re.IGNORECASE):
            citations.extend(
                matching_projects.loc[
                    matching_projects["sanctioned_amount"].notna(),
                    ["source_pdf", "page_number"],
                ]
                .drop_duplicates()
                .head(5)
                .to_dict(orient="records")
            )
        citations.extend(
            matching_releases[["source_pdf", "page_number"]]
            .drop_duplicates()
            .head(5)
            .to_dict(orient="records")
        )
        release_periods = sorted(
            matching_releases[YEAR_COLUMN].dropna().astype(str).unique().tolist()
        )
        answer = (
            f"**Verified sanctioned amount recorded:** {_format_inr(sanctioned_total)}.\n\n"
            f"**Reported actual releases:** {_format_inr(released_total)} "
            f"across {len(matching_releases):,} sourced release rows"
            + (f" in {', '.join(release_periods)}." if release_periods else ".")
            + "\n\nThese are separately sourced measures, not a like-for-like project comparison: "
            "the project extract has no parsed released amounts, and released records are college-level."
        )
        return {
            "answer": answer,
            "verified": bool(not matching_projects.empty or not matching_releases.empty),
            "citations": citations,
        }

    if re.search(r"\b(departments?|branches?)\b", normalized_query, re.IGNORECASE):
        result = query_department_funding(normalized_query)
        if result.get("status") == "ok":
            rows = result.get("rows", [])
            if rows and result.get("mode") == "single_department":
                answer = (
                    f"**{result['department']}** — {_format_inr(result['total_sanctioned_inr'])} "
                    f"verified sanctioned amount across {result['total_projects']:,} project records "
                    f"({result['with_amount']:,} with recorded amounts; "
                    f"{result['without_amount']:,} without)."
                )
                answer += "\n\n| Academic year | Series | Projects | Sanctioned amount |\n| --- | --- | ---: | ---: |"
                for row in rows:
                    answer += (
                        f"\n| {row['academic_year']} | {row['spp_series']} | "
                        f"{row['project_count']:,} | {_format_inr(row['sanctioned_inr'])} |"
                    )
            elif rows:
                order_column = (
                    "total_projects"
                    if re.search(r"\b(projects?|approvals?)\b", normalized_query, re.IGNORECASE)
                    else "sanctioned_inr"
                )
                ordered = sorted(
                    rows,
                    key=lambda row: row.get(order_column, 0),
                    reverse=True,
                )
                leader = ordered[0]
                metric_name = (
                    "project records"
                    if order_column == "total_projects"
                    else "verified sanctioned amount"
                )
                leader_value = (
                    f"{leader[order_column]:,}"
                    if order_column == "total_projects"
                    else _format_inr(leader[order_column])
                )
                answer = (
                    f"**Highest department by {metric_name}:** {leader['department']} "
                    f"({leader_value})."
                    "\n\n| Department | Projects | With amount | Sanctioned amount |\n"
                    "| --- | ---: | ---: | ---: |"
                )
                for row in ordered:
                    answer += (
                        f"\n| {row['department']} | {row['total_projects']:,} | "
                        f"{row['with_amount']:,} | {_format_inr(row['sanctioned_inr'])} |"
                    )
            else:
                answer = result.get("message", "No matching verified records were found.")
            return {
                "answer": answer,
                "verified": bool(result.get("verified")),
                "citations": result.get("citations", []),
            }

    result = answer_structured_query(normalized_query)
    if result.get("status") in {"ok", "ambiguous", "no_match"}:
        return {
            "answer": result.get("answer")
            or "No matching verified KSCST records were found.",
            "verified": bool(result.get("verified")),
            "citations": result.get("citations", []),
        }
    return {
        "answer": (
            "I couldn't map that question to a supported verified-data query. "
            "Try a college name, a department/branch, an academic year, or ask for a funding ranking."
        ),
        "verified": False,
        "citations": [],
    }


def _submit_question(
    query: str,
    projects: pd.DataFrame,
    releases: pd.DataFrame,
) -> None:
    question = query.strip()
    if not question:
        return
    answer = _assistant_response(question, projects, releases)
    st.session_state.chat_messages.append(
        {"role": "user", "content": question}
    )
    st.session_state.chat_messages.append(
        {
            "role": "assistant",
            "content": answer["answer"],
            "verified": answer["verified"],
            "citations": answer["citations"],
        }
    )


def _render_assistant_message(message: dict) -> None:
    with st.chat_message("assistant"):
        st.markdown(message["content"])
        if message.get("verified"):
            st.caption("Grounded in verified KSCST records.")
        else:
            st.caption("No verified answer was returned for this question.")
        source_lines = _citation_lines(message.get("citations", []))
        if source_lines:
            st.markdown("**Source references**\n" + "\n".join(source_lines))


if not PROJ_CSV.exists() or not INV_CSV.exists():
    st.error(
        "Processed datasets are missing from `data/processed/`. "
        "Run `python scripts/extract_dataset.py` first."
    )
    st.stop()

projects_df = load_projects()
inventory_df = load_inventory()
releases_df = load_releases()
if projects_df.empty:
    st.warning("The extracted KSCST project dataset is empty.")
    st.stop()

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []

all_years = sorted(projects_df[YEAR_COLUMN].dropna().astype(str).unique().tolist())
all_series = sorted(projects_df[SERIES_COLUMN].dropna().astype(str).unique().tolist())
with st.container(
    horizontal=True,
    vertical_alignment="center",
    wrap=False,
    key="topbar",
):
    st.markdown(
        """
        <div class="fs-brand">
          <div class="fs-brand-mark">FS</div>
          <div><strong>FundScope</strong><small>KSCST analytics</small></div>
        </div>
        """,
        unsafe_allow_html=True,
        width="content",
    )
    selected_view = st.segmented_control(
        "Dashboard navigation",
        [
            "Dashboard",
            "Funding Analytics",
            "College Insights",
            "AI Assistant",
            "Reports",
            "About",
        ],
        format_func=lambda label: f":material/{NAV_ICONS[label]}: {label}",
        default="Dashboard",
        key="navigation",
        label_visibility="collapsed",
        width="stretch",
        wrap=False,
        required=True,
        size="small",
    )
    with st.popover("Filters", icon=":material/tune:", width="content"):
        selected_years = st.multiselect(
            "Academic years",
            options=all_years,
            default=all_years,
            help="Clear all selections to include every academic year.",
        )
        selected_series = st.multiselect(
            "SPP series",
            options=all_series,
            default=all_series,
            help="Clear all selections to include every series.",
        )
        search_text = st.text_input(
            "Search college, district, branch, project ref, or source",
            icon=":material/search:",
        )
    appearance = st.segmented_control(
        "Appearance",
        ["Dark", "Light"],
        default="Dark",
        key="appearance",
        label_visibility="collapsed",
        width="content",
        wrap=False,
        required=True,
        size="small",
    )

if appearance == "Light":
    theme_css = """
      :root { color-scheme: light; }
      .stApp, [data-testid="stAppViewContainer"] { background: #f3f7fc !important; color: #172a43 !important; }
      [data-testid="stHeader"] { background: rgba(243,247,252,.9) !important; }
      [data-testid="stSidebar"] { background: #e8eff8 !important; color: #172a43 !important; }
      [data-testid="stMetric"], .st-key-dashboard-year-panel, .st-key-dashboard-district-panel,
      .st-key-dashboard-ranking-panel, .st-key-dashboard-assistant-panel,
      .st-key-dashboard-distribution-panel, .st-key-dashboard-quality-panel,
      .st-key-funding-year-panel, .st-key-funding-branch-panel, .st-key-funding-distribution-panel,
      .st-key-college-ranking-panel, .st-key-district-panel, .st-key-quality-panel,
      .st-key-chat-panel, .st-key-report-panel, .st-key-source-panel,
      .st-key-floating-assistant {
        background: linear-gradient(145deg, rgba(255,255,255,.92), rgba(235,243,252,.88)) !important;
        border-color: rgba(40,119,190,.2) !important; color: #172a43 !important;
      }
      [data-testid="stMetric"] label, [data-testid="stMetric"] [data-testid="stMetricValue"],
      [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] { color: #172a43; }
      input, textarea, [data-baseweb="select"] > div, [data-baseweb="input"] > div {
        background-color: #fff !important; color: #172a43 !important;
      }
      .st-key-topbar { background:rgba(248,251,255,.96) !important; border-color:rgba(40,119,190,.2) !important; }
      .st-key-hero-area { background:linear-gradient(115deg,#092343,#0c3560 58%,#104274) !important; border-color:rgba(40,119,190,.28) !important; }
      .st-key-navigation button[role="radio"], .st-key-appearance button[role="radio"] {
        background:transparent !important; color:#53657a !important;
      }
      .st-key-navigation button[role="radio"][aria-checked="true"],
      .st-key-appearance button[role="radio"][aria-checked="true"] {
        background:linear-gradient(120deg,#087bc0,#1765cf) !important; color:#fff !important;
      }
      .st-key-hero-suggestions button[role="radio"] { background:rgba(225,240,255,.72) !important; color:#244667 !important; border-color:rgba(40,119,190,.25) !important; }
      .st-key-hero-suggestions button[aria-checked="true"] { background:#087bc0 !important; color:#fff !important; }
      .fs-ranking-table { color:#172a43; }
      .fs-brand { color: #172a43; }
    """
else:
    theme_css = """
      :root { color-scheme: dark; }
      .stApp, [data-testid="stAppViewContainer"] { background: #061126 !important; color: #e9f4ff !important; }
      [data-testid="stHeader"] { background: rgba(6,17,38,.9) !important; }
      [data-testid="stSidebar"] { background: #081832 !important; color: #e9f4ff !important; }
      [data-testid="stMetric"], .st-key-dashboard-year-panel, .st-key-dashboard-district-panel,
      .st-key-dashboard-ranking-panel, .st-key-dashboard-assistant-panel,
      .st-key-dashboard-distribution-panel, .st-key-dashboard-quality-panel,
      .st-key-funding-year-panel, .st-key-funding-branch-panel, .st-key-funding-distribution-panel,
      .st-key-college-ranking-panel, .st-key-district-panel, .st-key-quality-panel,
      .st-key-chat-panel, .st-key-report-panel, .st-key-source-panel,
      .st-key-floating-assistant {
        background: linear-gradient(145deg, rgba(15,35,69,.9), rgba(7,22,47,.88)) !important;
        border-color: rgba(51,174,255,.24) !important; color: #e9f4ff !important;
      }
      [data-testid="stMetric"] label, [data-testid="stMetric"] [data-testid="stMetricValue"],
      [data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"] { color: #e9f4ff; }
      .st-key-topbar { background:rgba(7,19,42,.96) !important; border-color:rgba(51,174,255,.25) !important; }
      .st-key-hero-area { background:linear-gradient(115deg,#092343,#0c3560 58%,#104274) !important; border-color:rgba(51,174,255,.3) !important; }
      .st-key-navigation button[role="radio"], .st-key-appearance button[role="radio"] {
        background:transparent !important; color:#a9bfdc !important;
      }
      .st-key-navigation button[role="radio"][aria-checked="true"],
      .st-key-appearance button[role="radio"][aria-checked="true"] {
        background:linear-gradient(120deg,#078dde,#0757ec) !important; color:#fff !important;
      }
      .st-key-hero-suggestions button[role="radio"] { background:rgba(17,57,96,.82) !important; color:#c0ddf8 !important; border-color:rgba(51,174,255,.28) !important; }
      .st-key-hero-suggestions button[aria-checked="true"] { background:linear-gradient(120deg,#078dde,#0757ec) !important; color:#fff !important; }
      .fs-ranking-table { color:#e9f4ff; }
      .fs-brand { color: #e9f4ff; }
    """

st.markdown(
    f"""
    <style>
      {theme_css}
      [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stSidebar"], footer {{ display:none !important; }}
      [data-testid="stMainBlockContainer"] {{ padding-top:0 !important; }}
      .st-key-topbar {{
        position:sticky; top:.25rem; z-index:1000; margin-bottom:.55rem; padding:.38rem .55rem;
        border:1px solid rgba(51,174,255,.25); border-radius:1rem; backdrop-filter:blur(20px);
        box-shadow:0 12px 32px rgba(0,0,0,.2);
      }}
      .st-key-navigation [role="radiogroup"] {{ display:flex; flex-wrap:nowrap; overflow-x:auto; scrollbar-width:none; }}
      .st-key-navigation [role="radiogroup"]::-webkit-scrollbar {{ display:none; }}
      .st-key-navigation label {{ white-space:nowrap; }}
      .st-key-appearance [role="radiogroup"] {{ flex-wrap:nowrap; }}
      .fs-brand {{ display:flex; align-items:center; gap:.55rem; min-height:2.55rem; white-space:nowrap; }}
      .fs-brand-mark {{
        display:grid; place-items:center; width:2.25rem; height:2.25rem; border-radius:.72rem;
        background:linear-gradient(145deg,#11aaff,#2357ff); color:white; font-weight:800;
        box-shadow:0 0 24px rgba(20,157,255,.4); letter-spacing:-.08em;
      }}
      .fs-brand strong {{ display:block; font-size:1rem; letter-spacing:-.03em; }}
      .fs-brand small {{ display:block; opacity:.68; font-size:.61rem; letter-spacing:.02em; }}
      [data-testid="stMetric"] {{
        min-height:5.7rem; border:1px solid rgba(51,174,255,.25); border-radius:.95rem;
        padding:.75rem .9rem; backdrop-filter:blur(14px);
        box-shadow:0 10px 24px rgba(0,0,0,.12); transition:transform .22s ease, box-shadow .22s ease;
      }}
      [data-testid="stMetric"]:hover {{
        transform:translateY(-2px); box-shadow:0 14px 30px rgba(9,148,255,.16);
      }}
      [data-testid="stMetric"] [data-testid="stMetricValue"] {{ font-weight:750; letter-spacing:-.035em; }}
      .st-key-dashboard-year-panel, .st-key-dashboard-district-panel,
      .st-key-dashboard-ranking-panel, .st-key-dashboard-assistant-panel,
      .st-key-dashboard-distribution-panel, .st-key-dashboard-quality-panel,
      .st-key-funding-year-panel, .st-key-funding-branch-panel, .st-key-funding-distribution-panel,
      .st-key-college-ranking-panel, .st-key-district-panel, .st-key-quality-panel,
      .st-key-chat-panel, .st-key-report-panel, .st-key-source-panel {{
        border-radius:1.1rem; padding:1rem 1.1rem; border:1px solid rgba(51,174,255,.22);
        backdrop-filter:blur(15px); box-shadow:0 12px 32px rgba(0,0,0,.1);
        transition:transform .22s ease,border-color .22s ease;
      }}
      .st-key-dashboard-year-panel:hover, .st-key-dashboard-district-panel:hover,
      .st-key-dashboard-ranking-panel:hover, .st-key-dashboard-assistant-panel:hover,
      .st-key-funding-year-panel:hover, .st-key-funding-branch-panel:hover,
      .st-key-funding-distribution-panel:hover, .st-key-college-ranking-panel:hover,
      .st-key-district-panel:hover, .st-key-quality-panel:hover, .st-key-chat-panel:hover,
      .st-key-report-panel:hover, .st-key-source-panel:hover {{
        transform:translateY(-2px); border-color:rgba(30,183,255,.46);
      }}
      .st-key-floating-assistant {{
        position:fixed; right:1.15rem; bottom:1.15rem; z-index:1000;
        width:min(23rem,calc(100vw - 2rem)); max-height:72vh; overflow-y:auto;
        border-radius:1rem; padding:.75rem; border:1px solid rgba(51,174,255,.35);
        backdrop-filter:blur(20px); box-shadow:0 18px 48px rgba(0,0,0,.3);
      }}
      .st-key-hero-area {{
        margin:.15rem 0 .6rem; padding:.75rem .95rem .35rem; border:1px solid rgba(51,174,255,.28);
        border-radius:1rem; box-shadow:0 14px 35px rgba(0,0,0,.14);
      }}
      .fs-hero {{
        position:relative; display:flex; align-items:center; justify-content:space-between; gap:1.2rem;
        overflow:hidden; min-height:0; padding:.1rem .15rem .35rem; margin:0;
        animation:fs-rise .4s ease both;
      }}
      .fs-hero-copy {{ position:relative; z-index:1; max-width:62%; }}
      .fs-hero-aside {{
        position:relative; z-index:1; display:grid; grid-template-columns:repeat(2,minmax(6rem,1fr));
        gap:.55rem; min-width:14rem; padding-left:.9rem; border-left:1px solid rgba(130,192,238,.22);
      }}
      .fs-proof-item {{ padding:.4rem .55rem; border-radius:.7rem; background:rgba(17,77,125,.3); }}
      .fs-proof-item strong {{ display:block; color:#ecf8ff; font-size:1.05rem; }}
      .fs-proof-item span {{ color:#a9c5e1; font-size:.66rem; }}
      .fs-eyebrow {{ color:#69dcff; font-size:.64rem; font-weight:750; letter-spacing:.15em; text-transform:uppercase; }}
      .fs-hero h1 {{ max-width:48rem; margin:.38rem 0 .3rem; color:#f1f8ff; font-size:clamp(1.7rem,2.7vw,2.55rem); line-height:1.04; letter-spacing:-.055em; }}
      .fs-hero h1 span {{ color:#38d4ee; background:linear-gradient(90deg,#43deef,#4aa5ff); background-clip:text; -webkit-text-fill-color:transparent; }}
      .fs-hero p {{ max-width:42rem; margin:.35rem 0 0; color:#bfd2ec; font-size:.84rem; }}
      .fs-hero-note {{ margin-top:.48rem; color:#91afce; font-size:.67rem; }}
      .st-key-hero-search {{ margin:.1rem 0 .05rem; }}
      .st-key-hero-search [data-testid="stForm"] {{ border:0; padding:0; }}
      .st-key-hero-search input {{ border-radius:1rem; }}
      .st-key-hero-search button {{ border-radius:1rem; }}
      .st-key-hero-suggestions [role="radiogroup"] {{ display:flex; flex-wrap:nowrap; overflow-x:auto; }}
      .fs-ranking-table {{ width:100%; table-layout:fixed; border-collapse:collapse; font-size:.66rem; }}
      .fs-ranking-table th {{ padding:.34rem .25rem; border-bottom:1px solid rgba(105,160,217,.3); color:#69d7f3; font-size:.6rem; text-align:left; }}
      .fs-ranking-table td {{ padding:.38rem .25rem; border-bottom:1px solid rgba(105,160,217,.14); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
      .fs-ranking-table td:first-child,.fs-ranking-table th:first-child {{ width:1.5rem; text-align:center; }}
      .fs-ranking-table td:nth-child(3),.fs-ranking-table th:nth-child(3) {{ width:3.3rem; text-align:right; }}
      .fs-ranking-table td:last-child,.fs-ranking-table th:last-child {{ width:5.2rem; text-align:right; }}
      .fs-section-kicker {{ color:#45cbed; font-size:.7rem; font-weight:750; letter-spacing:.13em; text-transform:uppercase; }}
      .fs-footer {{ padding:1rem 0 .4rem; border-top:1px solid rgba(105,160,217,.18); color:#8da5c2; font-size:.74rem; }}
      @keyframes fs-rise {{ from {{ opacity:0; transform:translateY(8px); }} to {{ opacity:1; transform:translateY(0); }} }}
      @media (max-width:760px) {{
        .st-key-topbar {{ position:relative; }}
        .fs-hero {{ min-height:0; align-items:flex-start; padding:1rem; }}
        .fs-hero-copy {{ max-width:100%; }}
        .fs-hero-aside {{ display:none; }}
        .fs-hero h1 {{ font-size:1.65rem; }}
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

filtered_df = _filtered_projects(
    projects_df, selected_years, selected_series, search_text
)
filtered_release_df = _filtered_releases(
    releases_df, selected_years, selected_series
)
yearly_df = _yearly_funding(filtered_df, filtered_release_df)
department_df = _grouped_projects(filtered_df, "department")
district_df = _grouped_projects(filtered_df, "district")
district_df = district_df[
    district_df["district"].fillna("").astype(str).str.lower()
    != "other / unmapped"
]
college_data = filtered_df[
    filtered_df["college_name"].fillna("").astype(str).str.lower()
    != "unmapped college"
]
college_df = _grouped_projects(college_data, "college_name")
if "district" in college_data.columns and not college_df.empty:
    college_districts = (
        college_data.groupby("college_name", as_index=False)["district"]
        .first()
    )
    college_df = college_df.merge(college_districts, on="college_name", how="left")
top_colleges_df = (
    college_df[college_df["amount_records"] > 0]
    .sort_values(
        ["sanctioned_total_inr", "project_refs"],
        ascending=[False, False],
    )
    .head(10)
    .copy()
)
if not top_colleges_df.empty:
    top_colleges_df.insert(0, "rank", range(1, len(top_colleges_df) + 1))

sanctioned_total = float(filtered_df["sanctioned_amount"].dropna().sum())
released_total = float(filtered_release_df["total_released_inr"].dropna().sum())
valid_colleges = filtered_df[
    ~filtered_df["college_name"].fillna("").isin(["", "Unmapped College"])
]["college_name"].nunique()
recorded_amounts = int(filtered_df["sanctioned_amount"].notna().sum())
missing_amounts = int(filtered_df["sanctioned_amount"].isna().sum())
needs_review = (
    _flag_count(filtered_df["needs_verification"])
    if "needs_verification" in filtered_df
    else 0
)
duplicate_count = (
    _flag_count(filtered_df["is_duplicate_ref_in_series"])
    if "is_duplicate_ref_in_series" in filtered_df
    else 0
)

if selected_view == "Dashboard":
    with st.container(key="hero-area"):
        st.markdown(
            f"""
            <section class="fs-hero">
              <div class="fs-hero-copy">
                <div class="fs-eyebrow">Karnataka · KSCST · verified SPP records</div>
                <h1>Discover Insights into<br><span>Karnataka's College Funding</span></h1>
                <p>Explore, analyse and understand student project sponsorship through source-backed KSCST records.</p>
                <div class="fs-hero-note">40th–49th SPP series · 2016–17 to 2025–26 · Sanctioned and released amounts kept separate</div>
              </div>
              <div class="fs-hero-aside">
                <div class="fs-proof-item"><strong>{len(inventory_df):,}</strong><span>official source PDFs</span></div>
                <div class="fs-proof-item"><strong>{valid_colleges:,}</strong><span>mapped colleges</span></div>
                <div class="fs-proof-item"><strong>{len(projects_df):,}</strong><span>project records</span></div>
                <div class="fs-proof-item"><strong>{len(all_years)}</strong><span>academic years</span></div>
              </div>
            </section>
            """,
            unsafe_allow_html=True,
        )

        with st.container(key="hero-search"):
            with st.form("hero_search", border=False):
                with st.container(
                    horizontal=True,
                    vertical_alignment="center",
                    wrap=False,
                ):
                    hero_query = st.text_input(
                        "Ask about verified KSCST funding",
                        placeholder="Ask anything about college, branch or KSCST funding…",
                        label_visibility="collapsed",
                        key="hero_query",
                    )
                    hero_submit = st.form_submit_button(
                        "Search",
                        icon=":material/search:",
                        type="primary",
                        size="medium",
                    )
        hero_suggestion = st.pills(
            "Suggested questions",
            SUGGESTED_QUESTIONS,
            label_visibility="collapsed",
            key="hero-suggestions",
            wrap=False,
            size="small",
        )
        if hero_submit:
            _submit_question(
                hero_query or hero_suggestion or "",
                projects_df,
                releases_df,
            )

    metric_columns = st.columns(4)
    metric_columns[0].metric(
        "Total sanctioned funding",
        _format_inr(sanctioned_total),
        border=True,
        help="Sum of non-empty sanctioned_amount values in the filtered verified project records.",
    )
    metric_columns[1].metric(
        "Actual released funding",
        _format_inr(released_total) if not filtered_release_df.empty else "Unavailable",
        border=True,
        help="Reported college-level release records only; not inferred from sanctioned amounts.",
    )
    metric_columns[2].metric(
        "Sponsored projects",
        f"{len(filtered_df):,}",
        border=True,
        help="Extracted project records. Duplicate references remain separately flagged in data quality.",
    )
    metric_columns[3].metric(
        "Colleges covered",
        f"{valid_colleges:,}",
        border=True,
        help="Unique mapped college names represented in the filtered project records.",
    )
    st.caption(
        f"{len(filtered_df):,} project records · {recorded_amounts:,} with parsed sanctioned amounts · "
        f"{len(filtered_release_df):,} separate college-level release entries"
    )

    dashboard_year_col, dashboard_distribution_col = st.columns([1.55, 1])
    with dashboard_year_col:
        with st.container(border=True, key="dashboard-year-panel"):
            st.subheader("Year-wise funding trend")
            if yearly_df.empty:
                st.info("No year-wise records match the selected filters.")
            else:
                _render_year_comparison(yearly_df, height=270)
                st.caption(
                    "Missing release years are blank, not zero payments."
                )
    with dashboard_distribution_col:
        with st.container(border=True, key="dashboard-distribution-panel"):
            st.subheader("Branch funding distribution")
            branch_funding = department_df[
                department_df["amount_records"] > 0
            ].sort_values("sanctioned_total_inr", ascending=False).head(8)
            if branch_funding.empty:
                st.info("No parsed sanctioned amounts match the filters.")
            else:
                _render_donut_chart(
                    branch_funding,
                    "department",
                    "sanctioned_total_inr",
                    height=270,
                    alt="Distribution of recorded sanctioned funding across engineering branches.",
                )

    dashboard_rank_col, dashboard_district_col, dashboard_quality_col = st.columns(
        [1.25, 1, 0.9]
    )
    with dashboard_rank_col:
        with st.container(border=True, key="dashboard-ranking-panel"):
            st.subheader("Top 10 colleges")
            if top_colleges_df.empty:
                st.info("No colleges with recorded sanctioned amounts match the filters.")
            else:
                st.markdown(
                    _ranking_table(top_colleges_df),
                    unsafe_allow_html=True,
                )
    with dashboard_district_col:
        with st.container(border=True, key="dashboard-district-panel"):
            st.subheader("District participation")
            district_chart = district_df.sort_values(
                "project_refs", ascending=False
            ).head(10)
            if district_chart.empty:
                st.info("No mapped district records match the selected filters.")
            else:
                _render_bar_chart(
                    district_chart,
                    "district",
                    "project_refs",
                    horizontal=True,
                    height=310,
                    alt="Top Karnataka districts ranked by verified KSCST project records.",
                )
    with dashboard_quality_col:
        with st.container(border=True, key="dashboard-quality-panel"):
            st.subheader("Data quality")
            st.metric("Amount recorded", f"{recorded_amounts:,}", border=True)
            st.metric("Needs review", f"{needs_review:,}", border=True)
            st.caption(
                f"{missing_amounts:,} amounts missing · {duplicate_count:,} duplicate refs flagged"
            )

elif selected_view == "Funding Analytics":
    st.markdown('<div class="fs-section-kicker">Funding Analytics</div>', unsafe_allow_html=True)
    st.header("Sanctioned and released funding")
    st.caption(
        "Sanctioned totals are calculated from extracted project records. Actual released totals come from separately parsed college-level NEFT/release records."
    )
    with st.container(border=True, key="funding-year-panel"):
        st.subheader("Year-wise sanctioned vs. released")
        if yearly_df.empty:
            st.info("No year-wise data matches the current filters.")
        else:
            _render_year_comparison(yearly_df, height=410)
            period_names = sorted(
                filtered_release_df[YEAR_COLUMN].dropna().astype(str).unique().tolist()
            )
            st.caption(
                "Released data is present for: "
                + (", ".join(period_names) if period_names else "no selected periods")
                + ". Missing periods remain blank and are not represented as zero."
            )

    branch_left, branch_right = st.columns(2)
    with branch_left:
        with st.container(border=True, key="funding-branch-panel"):
            st.subheader("Branch participation")
            branch_chart = department_df.sort_values(
                "project_refs", ascending=False
            ).head(12)
            if branch_chart.empty:
                st.info("No department records match the filters.")
            else:
                _render_bar_chart(
                    branch_chart,
                    "department",
                    "project_refs",
                    horizontal=True,
                    height=390,
                    alt="Engineering branches ranked by verified KSCST project references.",
                )
    with branch_right:
        with st.container(border=True, key="funding-distribution-panel"):
            st.subheader("Verified sanctioned funding by branch")
            branch_funding = department_df[
                department_df["amount_records"] > 0
            ].sort_values("sanctioned_total_inr", ascending=False).head(12)
            if branch_funding.empty:
                st.info("No parsed sanctioned amounts match the filters.")
            else:
                _render_bar_chart(
                    branch_funding,
                    "department",
                    "sanctioned_total_inr",
                    horizontal=True,
                    height=390,
                    monetary=True,
                    alt="Recorded sanctioned funding totals by engineering branch; branches without parsed amounts are omitted.",
                )
    st.info(
        "Released entries are not project-level matches for the extracted sanctioned rows. "
        "Do not interpret the chart as a per-project payment reconciliation."
    )

elif selected_view == "College Insights":
    st.markdown('<div class="fs-section-kicker">College Insights</div>', unsafe_allow_html=True)
    st.header("College rankings and Karnataka participation")
    insights_left, insights_right = st.columns([1.2, 1])
    with insights_left:
        with st.container(border=True, key="college-ranking-panel"):
            st.subheader("Top 10 college rankings")
            if top_colleges_df.empty:
                st.info("No colleges with recorded sanctioned amounts match the current filters.")
            else:
                ranking_view = top_colleges_df[
                    ["rank", "college_name", "district", "project_refs", "sanctioned_total_inr"]
                ].copy()
                _render_bar_chart(
                    ranking_view,
                    "college_name",
                    "sanctioned_total_inr",
                    horizontal=True,
                    height=max(360, 60 + 38 * len(ranking_view)),
                    monetary=True,
                    alt="Top colleges ranked by verified recorded sanctioned amounts.",
                )
                st.dataframe(
                    ranking_view,
                    hide_index=True,
                    height=360,
                    alt="Ranked college names, districts, project counts and recorded sanctioned totals.",
                )
                st.caption(
                    "Funding totals include only parsed sanctioned amounts; incomplete records are not treated as zero."
                )
    with insights_right:
        with st.container(border=True, key="district-panel"):
            st.subheader("Karnataka district-wise participation")
            district_chart = district_df.sort_values(
                "project_refs", ascending=False
            ).head(15)
            if district_chart.empty:
                st.info("No mapped district records match the current filters.")
            else:
                _render_bar_chart(
                    district_chart,
                    "district",
                    "project_refs",
                    horizontal=True,
                    height=max(390, 55 + 30 * len(district_chart)),
                    alt="Karnataka districts ranked by verified KSCST project records.",
                )
                st.dataframe(
                    district_df[["district", "project_refs", "amount_records", "sanctioned_total_inr"]]
                    .sort_values("project_refs", ascending=False),
                    hide_index=True,
                    height=330,
                    alt="Project participation and recorded sanctioned totals by mapped Karnataka district.",
                )

    with st.container(border=True, key="quality-panel"):
        st.subheader("Data quality overview")
        quality_columns = st.columns(4)
        quality_columns[0].metric("Records with sanctioned amount", f"{recorded_amounts:,}", border=True)
        quality_columns[1].metric("Amount not recorded", f"{missing_amounts:,}", border=True)
        quality_columns[2].metric("Flagged for verification", f"{needs_review:,}", border=True)
        quality_columns[3].metric("Duplicate refs flagged", f"{duplicate_count:,}", border=True)
        quality_df = pd.DataFrame(
            [
                {"Quality check": "Project records in current filters", "Count": len(filtered_df)},
                {"Quality check": "Rows with parsed sanctioned amount", "Count": recorded_amounts},
                {"Quality check": "Rows without parsed sanctioned amount", "Count": missing_amounts},
                {"Quality check": "Rows marked needs_verification", "Count": needs_review},
                {"Quality check": "Duplicate project references flagged", "Count": duplicate_count},
            ]
        )
        st.dataframe(
            quality_df,
            hide_index=True,
            alt="Counts of recorded, missing, review-flagged and duplicate project records.",
        )

elif selected_view == "AI Assistant":
    st.markdown('<div class="fs-section-kicker">AI Assistant</div>', unsafe_allow_html=True)
    st.header("Ask FundScope about KSCST funding")
    st.caption(
        "Answers use the existing backend analytics over verified records. Dashboard filters do not change assistant query scope."
    )
    with st.container(border=True, key="chat-panel"):
        for chat_message in st.session_state.chat_messages:
            if chat_message["role"] == "user":
                with st.chat_message("user"):
                    st.markdown(chat_message["content"])
            else:
                _render_assistant_message(chat_message)
        if not st.session_state.chat_messages:
            st.chat_message("assistant").markdown(
                "Welcome. Ask for a college's recorded sanctioned funding, a department comparison, a ranking, or reported release coverage."
            )
        suggested_question = st.pills(
            "Suggested questions",
            SUGGESTED_QUESTIONS,
            label_visibility="collapsed",
            key="assistant_suggestion",
            wrap=True,
        )
        assistant_query = st.chat_input(
            "Ask about verified KSCST college funding…"
        )
        if assistant_query:
            _submit_question(assistant_query, projects_df, releases_df)
            st.rerun()
        elif suggested_question:
            st.button(
                f"Ask: {suggested_question}",
                icon=":material/send:",
                key="send_suggested_question",
                on_click=_submit_question,
                args=(suggested_question, projects_df, releases_df),
            )

elif selected_view == "Reports":
    st.markdown('<div class="fs-section-kicker">Reports</div>', unsafe_allow_html=True)
    st.header("Download filtered KSCST reports")
    st.caption(
        "Project exports follow all selected filters. Release exports follow selected years and SPP series; project text search cannot be mapped to college-level release rows."
    )
    with st.container(border=True, key="report-panel"):
        csv_col, excel_col = st.columns(2)
        with csv_col:
            st.download_button(
                "Download project records (CSV)",
                data=filtered_df.to_csv(index=False).encode("utf-8"),
                file_name="fundscope_filtered_project_records.csv",
                mime="text/csv",
                icon=":material/download:",
                width="stretch",
            )
        excel_buffer = BytesIO()
        with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
            filtered_df.to_excel(
                writer,
                sheet_name="Project records",
                index=False,
            )
            filtered_release_df.to_excel(
                writer,
                sheet_name="Reported releases",
                index=False,
            )
            inventory_df.to_excel(
                writer,
                sheet_name="Source inventory",
                index=False,
            )
        with excel_col:
            st.download_button(
                "Download workbook (Excel)",
                data=excel_buffer.getvalue(),
                file_name="fundscope_filtered_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/download:",
                width="stretch",
            )

    st.subheader(f"Filtered project records ({len(filtered_df):,})")
    display_columns = [
        "spp_series",
        "academic_year",
        "project_ref",
        "college_name",
        "district",
        "department",
        "sanctioned_amount",
        "released_amount",
        "is_duplicate_ref_in_series",
        "needs_verification",
        "source_pdf",
        "page_number",
    ]
    visible_columns = [column for column in display_columns if column in filtered_df.columns]
    st.dataframe(
        filtered_df[visible_columns].head(500),
        hide_index=True,
        height=440,
        alt="Preview of filtered verified KSCST project records with source PDF and page references.",
    )
    st.caption("Preview shows up to 500 rows; downloads contain all matching rows.")

    with st.container(border=True, key="source-panel"):
        st.subheader("Reported release source records")
        if filtered_release_df.empty:
            st.info("No reported actual release rows match the selected years and series.")
        else:
            release_summary = (
                filtered_release_df.groupby(
                    [SERIES_COLUMN, YEAR_COLUMN], as_index=False
                )
                .agg(
                    release_rows=("total_released_inr", "count"),
                    released_total_inr=("total_released_inr", "sum"),
                )
                .sort_values([YEAR_COLUMN, SERIES_COLUMN])
            )
            st.dataframe(
                release_summary,
                hide_index=True,
                alt="Sourced college-level release records grouped by SPP series and academic year.",
            )

else:
    st.markdown('<div class="fs-section-kicker">About FundScope</div>', unsafe_allow_html=True)
    st.header("Transparent KSCST funding intelligence")
    st.write(
        "FundScope analyses the Karnataka State Council for Science and Technology "
        "Student Project Programme (KSCST SPP). Sanctioned project amounts and actual "
        "college-level release records are maintained as separate measures."
    )
    st.info(
        "The dashboard uses processed official KSCST SPP PDF extracts. It does not impute missing amounts, "
        "equate sanctioned funding with released funding, or substitute synthetic statistics."
    )
    st.subheader("Data coverage")
    about_col1, about_col2, about_col3 = st.columns(3)
    about_col1.metric("Source PDFs indexed", f"{len(inventory_df):,}", border=True)
    about_col2.metric("PDF pages indexed", f"{int(inventory_df['total_pages'].sum()):,}", border=True)
    about_col3.metric("Release periods with source rows", f"{releases_df[YEAR_COLUMN].nunique():,}", border=True)
    st.caption(
        "Actual releases currently appear in the separate source records for "
        + (
            ", ".join(sorted(releases_df[YEAR_COLUMN].dropna().astype(str).unique().tolist()))
            if not releases_df.empty
            else "no periods"
        )
        + ". Absence of a row means unavailable in the parsed release dataset, not zero."
    )
    st.subheader("Source PDF inventory")
    st.dataframe(
        inventory_df[
            [
                column
                for column in [
                    "spp_series",
                    "academic_year",
                    "source_pdf",
                    "total_pages",
                    "project_refs_found",
                    "ocr_required",
                ]
                if column in inventory_df.columns
            ]
        ],
        hide_index=True,
        alt="Official KSCST SPP PDF files indexed by series, year, page count and extracted project references.",
    )

with st.container(key="floating-assistant"):
    floating_open = st.toggle(
        "FundScope AI assistant",
        value=False,
        key="floating_assistant_open",
    )
    if floating_open:
        st.caption("Grounded answers with KSCST PDF/page references.")
        floating_suggestion = st.pills(
            "Suggested questions",
            SUGGESTED_QUESTIONS[:2],
            label_visibility="collapsed",
            key="floating_assistant_suggestion",
            wrap=True,
        )
        with st.form("floating_assistant_form", border=False):
            floating_query = st.text_input(
                "Ask about KSCST funding",
                placeholder="Ask a funding question…",
                label_visibility="collapsed",
                key="floating_assistant_query",
            )
            floating_submit = st.form_submit_button(
                "Send",
                icon=":material/send:",
                type="primary",
                width="stretch",
            )
        if floating_submit:
            _submit_question(
                floating_query or floating_suggestion or "",
                projects_df,
                releases_df,
            )
        for floating_message in st.session_state.chat_messages[-4:]:
            if floating_message["role"] == "user":
                with st.chat_message("user"):
                    st.markdown(floating_message["content"])
            else:
                _render_assistant_message(floating_message)

st.markdown(
    """
    <div class="fs-footer">
      <strong>FundScope</strong> &nbsp;|&nbsp; KSCST Student Project Funding Analytics
      <span style="float:right">Verified source records · Sanctioned ≠ released</span>
    </div>
    """,
    unsafe_allow_html=True,
)
