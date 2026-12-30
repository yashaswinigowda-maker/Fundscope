"""Focused API tests for evidence-backed assistant queries."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.analytics import get_district_distribution


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("query", "expected_tool", "expected_chart"),
    [
        ("Which college received the highest funding?", "search_college_funding", "bar"),
        ("Show year-wise funding trends.", "analyze_yearly_trends", "bar"),
        ("Compare funding across colleges.", "compare_college_funding", "bar"),
        ("Which department received the highest funding?", "analyze_department_funding", "bar"),
        ("What is the total sanctioned funding?", "calculate_funding_totals", None),
        ("Show the top 10 funded projects.", "search_project_funding", "bar"),
        ("Compare sanctioned and released amounts.", "compare_sanctioned_released", "bar"),
        ("Find projects funded in 2024-25.", "search_project_funding", "bar"),
    ],
)
def test_suggested_queries_return_tool_results(client, query, expected_tool, expected_chart):
    response = client.post("/api/chat", json={"query": query})

    assert response.status_code == 200
    result = response.json()
    assert result["success"] is True
    assert result["tool_used"] == expected_tool
    assert isinstance(result["answer"], str) and result["answer"]
    assert bool(result["sources"])
    assert all(source["source_pdf"] and source["page_number"] for source in result["sources"])
    if expected_chart:
        chart = result["chart"]
        assert chart["type"] == expected_chart
        assert chart["x"]
        assert chart["series"]
        assert all(len(series["data"]) == len(chart["x"]) for series in chart["series"])
    else:
        assert result["chart"] is None


def test_sanctioned_total_answer_includes_partial_coverage(client):
    result = client.post(
        "/api/chat", json={"query": "What is the total sanctioned funding?"}
    ).json()

    assert "Verified sanctioned amount in extracted project records:" in result["answer"]
    assert "₹" in result["answer"]
    assert "of" in result["answer"]


def test_academic_year_project_filter_is_applied(client):
    result = client.post(
        "/api/chat", json={"query": "Find projects funded in 2024-25."}
    ).json()

    assert result["filters"]["academic_year"] == ["2024-25"]
    assert result["analytics"]["rows"]
    assert all(row["academic_year"] == "2024-25" for row in result["analytics"]["rows"])


def test_specific_college_query_uses_that_colleges_records(client):
    ranked = client.post(
        "/api/chat", json={"query": "Which college received the highest funding?"}
    ).json()
    college = ranked["analytics"]["rows"][0]["college_name"]
    result = client.post(
        "/api/chat",
        json={"query": f"How much funding was sanctioned to {college}?"},
    ).json()

    assert result["tool_used"] == "search_college_funding"
    assert result["success"] is True
    assert result["analytics"]["college_name"] == college
    assert result["analytics"]["total_sanctioned_inr"] > 0


def test_department_distribution_returns_pie_chart(client):
    result = client.post(
        "/api/chat", json={"query": "Show department funding distribution"}
    ).json()

    assert result["success"] is True
    assert result["chart"]["type"] == "pie"
    assert result["chart"]["x"]
    assert len(result["chart"]["y"]) == len(result["chart"]["x"])


def test_dashboard_returns_all_district_counts(client):
    result = client.get("/api/dashboard").json()

    districts = result["district_distribution"]
    assert len(districts) > 8
    assert districts == get_district_distribution()
    assert all(row["project_refs"] > 0 for row in districts)


def test_series_sanctioned_totals_include_coverage_and_never_zero_missing(client):
    result = client.get("/api/dashboard").json()
    series = {row["spp_series"]: row for row in result["series_distribution"]}

    for key in ("40S", "45S", "46S", "47S", "48S", "49S"):
        row = series[key]
        assert row["sanctioned_amount_verified"] <= row["project_refs"]
        if row["sanctioned_amount_verified"] == 0:
            assert row["sanctioned_total_inr"] is None
        else:
            assert row["sanctioned_total_inr"] > 0


def test_45s_single_project_summary_cites_sanction_page(client):
    result = client.get(
        "/api/projects", params={"spp_series": "45S", "search": "45S_MBA_073"}
    ).json()

    assert result["total"] == 1
    project = result["items"][0]
    assert project["sanctioned_amount"] == 8000
    assert project["page_number"] == 240
    assert project["sanctioned_page_number"] == 2
    assert "8,000.00" in project["sanctioned_source_context"]


def test_yearly_assistant_keeps_missing_series_as_chart_gaps(client):
    result = client.post(
        "/api/chat", json={"query": "Show year-wise funding trends."}
    ).json()
    rows = result["analytics"]["rows"]
    sanctioned = next(series for series in result["chart"]["series"] if series["name"] == "Sanctioned")

    for index, row in enumerate(rows):
        if row["sanctioned_records"] == 0:
            assert row["sanctioned_total_inr"] is None
            assert sanctioned["data"][index] is None


def test_missing_record_query_returns_required_no_data_message(client):
    result = client.post(
        "/api/chat",
        json={"query": "How much did the imaginary College of Mars receive?"},
    ).json()

    assert result["success"] is False
    assert result["answer"] == (
        "Sorry, the requested information is not available in the currently processed KSCST records."
    )
