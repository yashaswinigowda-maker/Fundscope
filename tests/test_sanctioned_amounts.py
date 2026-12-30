import pytest

from scripts.sanctioned_amounts import (
    map_single_project_summaries,
    merge_sanctioned_and_budget_records,
    merge_sanctioned_records,
    parse_budget_recommended_table_rows,
    parse_sanctioned_table_rows,
)


@pytest.mark.parametrize(
    ("header", "row", "expected_ref", "expected_amount"),
    [
        (
            ["Sl. No.", "Ref.", "Title", "Branch", "Guide", "Student", "SANCTIONED AMOUNT (Rs.)"],
            ["1)", "4 0S_BE_1497", "Solar project", "ECE", "Guide", "Student", "7,500.00"],
            "40S_BE_1497",
            7500,
        ),
        (
            ["Sl. No.", "Ref.", "Title", "Branch", "Guide", "Student", "SANCTIONED AMOUNT (Rs.)"],
            ["100)", "40 S_R_MTEC\nH_008", "Soil remediation", "Civil", "Guide", "Student", "7,000.00"],
            "40S_R_MTECH_008",
            7000,
        ),
        (
            ["Sl. No.", "Ref.", "Title", "Course", "Branch", "Guide", "Student", "AMOUNT SANCTIONED (RS.)"],
            ["1.", "46S_BE_5353", "Project", "B.E.", "ECE", "Guide", "Student", "5,000.00"],
            "46S_BE_5353",
            5000,
        ),
        (
            ["Sl. No.", "Ref.", "Title", "Course", "Branch", "Guide", "Student", "AMOUNT SANCTIONED (Rs.)"],
            ["1.", "47S_BE_0761", "Zynq system", "B.E.", "ECE", "Guide", "Student", "5,000.00"],
            "47S_BE_0761",
            5000,
        ),
        (
            ["Sl. No.", "Ref.", "Title", "Course", "Branch", "Guide", "Student", "AMOUNT SANCTIONED (Rs.)"],
            ["1.", "48S_BE_3350", "Project", "B.E.", "ECE", "Guide", "Student", "4,500.00"],
            "48S_BE_3350",
            4500,
        ),
        (
            ["Sl. No.", "Ref.", "Title", "Course", "Branch", "Guide", "Student", None, None, "AMOUNT SANCTIONED (Rs.)"],
            ["1.", "49S_MTECH_0\n049", "Project", "M.Tech", "Design", "Guide", "Student", None, None, "4 , 5 0 0 . 0 0*"],
            "49S_MTECH_0049",
            4500,
        ),
    ],
)
def test_sanctioned_column_layouts(header, row, expected_ref, expected_amount):
    records = parse_sanctioned_table_rows([[header, row]], page_number=4)

    assert records == [{
        "project_ref": expected_ref,
        "sanctioned_amount": expected_amount,
        "page_number": 4,
        "raw_table_row": " | ".join(str(cell or "").replace("\n", " / ") for cell in row),
    }]


def test_budget_recommended_column_is_recorded_as_sanctioned_with_source():
    table = [[
        "Sl. No.", "PROJECT REFERENCE NO.", "PROJECT TITLE", "BUDGET RECOMMENDED",
    ], ["1.", "45S_BE_4448", "Project", "6,000.00"]]

    assert parse_budget_recommended_table_rows([table], page_number=3) == [{
        "project_ref": "45S_BE_4448",
        "sanctioned_amount": 6000,
        "sanctioned_amount_source": "budget recommended",
        "page_number": 3,
        "raw_table_row": "1. | 45S_BE_4448 | Project | 6,000.00",
    }]


def test_budget_recommended_headerless_continuation_uses_amount_column():
    continuation_row = [
        "1.", "45S_BE_4448", "Project", "B.E.", "ECE", "Guide", "Student",
        "6,000.00", "YES", "NO",
    ]

    records = parse_budget_recommended_table_rows(
        [[continuation_row]], page_number=4, amount_tail_columns=2
    )

    assert records[0]["sanctioned_amount"] == 6000
    assert records[0]["sanctioned_amount_source"] == "budget recommended"


def test_existing_sanctioned_amount_takes_priority_over_recommended_budget():
    merged = merge_sanctioned_and_budget_records(
        [{
            "project_ref": "45S_MBA_073",
            "sanctioned_amount": 8000,
            "sanctioned_amount_source": "single-project sanctioned summary",
            "page_number": 2,
        }],
        [
            {
                "project_ref": "45S_MBA_073",
                "sanctioned_amount": 9000,
                "sanctioned_amount_source": "budget recommended",
                "page_number": 240,
            },
            {
                "project_ref": "45S_BE_4448",
                "sanctioned_amount": 6000,
                "sanctioned_amount_source": "budget recommended",
                "page_number": 3,
            },
        ],
    )

    by_ref = {record["project_ref"]: record for record in merged}
    assert by_ref["45S_MBA_073"]["sanctioned_amount"] == 8000
    assert by_ref["45S_MBA_073"]["sanctioned_amount_source"] == "single-project sanctioned summary"
    assert by_ref["45S_BE_4448"]["sanctioned_amount"] == 6000


def test_headerless_continuation_rows_keep_the_sanctioned_column():
    continuation_row = [
        "996.", "4 8S_BE_3350", "CRIME DETECTION AND ANALYSIS", "B.E.",
        "COMPUTER SCIENCE AND ENGINEERING", "Guide", None, None, "Student",
        None, None, "4,500.00", "NO", "",
    ]

    records = parse_sanctioned_table_rows(
        [[continuation_row]], page_number=292, amount_tail_columns=2
    )

    assert records[0]["project_ref"] == "48S_BE_3350"
    assert records[0]["sanctioned_amount"] == 4500


def test_45s_summary_is_assigned_only_to_its_single_project():
    summary = {
        "VTUPGCENTREMYSURU": {
            "college_name": "V.T.U. P.G. CENTRE, MYSURU",
            "project_count": 1,
            "sanctioned_amount": 8000,
            "page_number": 2,
            "raw_table_row": "V.T.U. P.G. CENTRE, MYSURU | 1 | 8,000.00",
        }
    }

    records = map_single_project_summaries(
        summary, {"VTUPGCENTREMYSURU": [("45S_MBA_073", 240)]}
    )

    assert records[0]["project_ref"] == "45S_MBA_073"
    assert records[0]["sanctioned_amount"] == 8000
    assert records[0]["page_number"] == 2
    assert records[0]["project_page_number"] == 240
    assert map_single_project_summaries(
        {**summary, "VTUPGCENTREMYSURU": {**summary["VTUPGCENTREMYSURU"], "project_count": 2}},
        {"VTUPGCENTREMYSURU": [("45S_MBA_073", 240)]},
    ) == []


def test_duplicate_project_refs_are_counted_once_and_conflicts_fail():
    records = [
        {"project_ref": "49S_BE_4535", "sanctioned_amount": 4000, "page_number": 4},
        {"project_ref": "49S_BE_4535", "sanctioned_amount": 4000, "page_number": 5},
    ]

    assert len(merge_sanctioned_records(records)) == 1
    with pytest.raises(ValueError, match="Conflicting sanctioned amounts"):
        merge_sanctioned_records([
            *records,
            {"project_ref": "49S_BE_4535", "sanctioned_amount": 5000, "page_number": 6},
        ])
