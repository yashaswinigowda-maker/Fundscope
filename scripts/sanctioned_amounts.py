"""Extract project sanctions only from explicitly labeled PDF table columns."""
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pdfplumber


PROJECT_REF_RE = re.compile(r"\b\d{2}S_[A-Z0-9]+(?:_[A-Z0-9]+)+\b", re.IGNORECASE)
AMOUNT_RE = re.compile(r"^(?:RS\.?|INR|₹)?([\d,]+(?:\.\d{1,2})?)\*?$", re.IGNORECASE)
COLLEGE_SECTION_RE = re.compile(
    r"^\s*\d{1,3}\.\s+(.+\b(?:COLLEGE|CENTRE|CENTER|UNIVERSITY|INSTITUTE|"
    r"INSTITUTION|TECHNOLOGY|SCHOOL|ACADEMY)\b.*)$",
    re.IGNORECASE,
)


def _normalized_cell(value: object) -> str:
    return re.sub(r"\s+", "", str(value or "")).upper()


def _project_ref(row: List[Optional[str]]) -> Optional[str]:
    for cell in row:
        normalized = _normalized_cell(cell)
        match = PROJECT_REF_RE.fullmatch(normalized)
        if match:
            return match.group(0).upper()
    joined = _normalized_cell("".join(str(cell or "") for cell in row))
    match = PROJECT_REF_RE.search(joined)
    return match.group(0).upper() if match else None


def _sanctioned_column(header: List[Optional[str]]) -> Optional[int]:
    candidates = [
        index
        for index, cell in enumerate(header)
        if "SANCTIONED" in str(cell or "").upper()
        and "AMOUNT" in str(cell or "").upper()
    ]
    return candidates[-1] if candidates else None


def _budget_recommended_column(header: List[Optional[str]]) -> Optional[int]:
    candidates = [
        index
        for index, cell in enumerate(header)
        if "BUDGET" in str(cell or "").upper()
        and "RECOMMENDED" in str(cell or "").upper()
    ]
    return candidates[-1] if candidates else None


def _parse_amount(value: Optional[str]) -> Optional[float]:
    normalized = re.sub(r"\s+", "", str(value or "")).replace(",", "")
    match = AMOUNT_RE.fullmatch(normalized)
    if not match:
        return None
    amount = float(match.group(1))
    return amount if amount > 0 else None


def parse_sanctioned_table_rows(
    tables: List[List[List[Optional[str]]]],
    page_number: int,
    amount_tail_columns: Optional[int] = None,
) -> List[Dict[str, object]]:
    """Return records from tables whose project amount column says sanctioned."""
    return _parse_amount_table_rows(
        tables,
        page_number,
        amount_tail_columns,
        _sanctioned_column,
        None,
        skip_recommended=True,
    )


def parse_budget_recommended_table_rows(
    tables: List[List[List[Optional[str]]]],
    page_number: int,
    amount_tail_columns: Optional[int] = None,
) -> List[Dict[str, object]]:
    """Return records from tables with an explicitly labeled recommended budget column."""
    return _parse_amount_table_rows(
        tables,
        page_number,
        amount_tail_columns,
        _budget_recommended_column,
        "budget recommended",
    )


def _parse_amount_table_rows(
    tables: List[List[List[Optional[str]]]],
    page_number: int,
    amount_tail_columns: Optional[int],
    column_selector: Callable[[List[Optional[str]]], Optional[int]],
    amount_source: Optional[str],
    *,
    skip_recommended: bool = False,
) -> List[Dict[str, object]]:
    records = []
    for table in tables:
        if not table:
            continue
        header = table[0] or []
        if skip_recommended and any("RECOMMENDED" in str(cell or "").upper() for cell in header):
            continue
        amount_column = column_selector(header)
        has_header = amount_column is not None
        if not has_header and amount_tail_columns is None:
            continue
        if has_header:
            tail_columns = len(header) - amount_column - 1
            rows = table[1:]
        else:
            tail_columns = amount_tail_columns
            rows = table
        for row in rows:
            project_ref = _project_ref(row)
            if project_ref is None:
                continue
            row_amount_column = amount_column if has_header else len(row) - tail_columns - 1
            if row_amount_column < 0 or row_amount_column >= len(row):
                continue
            record = {
                "project_ref": project_ref,
                "sanctioned_amount": _parse_amount(row[row_amount_column]),
                "page_number": page_number,
                "raw_table_row": " | ".join(str(cell or "").replace("\n", " / ") for cell in row),
            }
            if amount_source is not None:
                record["sanctioned_amount_source"] = amount_source
            records.append(record)
    return records


def extract_sanctioned_tables(pdf_path: Path) -> List[Dict[str, object]]:
    records = []
    amount_tail_columns = None
    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            for table in page.extract_tables() or []:
                header = table[0] if table else []
                amount_column = _sanctioned_column(header)
                if amount_column is not None:
                    amount_tail_columns = len(header) - amount_column - 1
                records.extend(parse_sanctioned_table_rows(
                    [table], page_number, amount_tail_columns
                ))
    return records


def extract_budget_recommended_tables(pdf_path: Path) -> List[Dict[str, object]]:
    records = []
    amount_tail_columns = None
    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            for table in page.extract_tables() or []:
                header = table[0] if table else []
                amount_column = _budget_recommended_column(header)
                if amount_column is not None:
                    amount_tail_columns = len(header) - amount_column - 1
                records.extend(parse_budget_recommended_table_rows(
                    [table], page_number, amount_tail_columns
                ))
    return records


def extract_single_project_summary_sanctions(pdf_path: Path) -> List[Dict[str, object]]:
    """Map an explicit one-project sanctioned college summary to its sole project."""
    summaries = {}
    project_rows = {}
    with pdfplumber.open(pdf_path) as pdf:
        current_college = ""
        for page_number, page in enumerate(pdf.pages, start=1):
            for line in (page.extract_text() or "").splitlines():
                match = COLLEGE_SECTION_RE.match(line)
                if match:
                    current_college = re.sub(r"\s+", " ", match.group(1)).strip()

            for table in page.extract_tables() or []:
                if not table:
                    continue
                header = table[0] or []
                normalized = [re.sub(r"\s+", " ", str(cell or "")).upper() for cell in header]
                college_column = next(
                    (i for i, cell in enumerate(normalized) if "COLLEGE" in cell or "INSTITUTION" in cell),
                    None,
                )
                count_column = next(
                    (i for i, cell in enumerate(normalized) if "PROJECT" in cell and ("APPROVED" in cell or "NO." in cell)),
                    None,
                )
                amount_column = _sanctioned_column(header)
                if college_column is not None and count_column is not None and amount_column is not None:
                    for row in table[1:]:
                        if max(college_column, count_column, amount_column) >= len(row):
                            continue
                        name = re.sub(r"\s+", " ", str(row[college_column] or "")).strip()
                        count_match = re.fullmatch(r"\s*(\d+)\s*", str(row[count_column] or ""))
                        amount = _parse_amount(row[amount_column])
                        if name and count_match and amount is not None:
                            summaries[_normalized_cell(name)] = {
                                "college_name": name,
                                "project_count": int(count_match.group(1)),
                                "sanctioned_amount": amount,
                                "sanctioned_amount_source": "single-project sanctioned summary",
                                "page_number": page_number,
                                "raw_table_row": " | ".join(
                                    str(cell or "").replace("\n", " / ") for cell in row
                                ),
                            }

                if not current_college:
                    continue
                for row in table[1:]:
                    project_ref = _project_ref(row)
                    if project_ref:
                        project_rows.setdefault(_normalized_cell(current_college), []).append(
                            (project_ref, page_number)
                        )

    return map_single_project_summaries(summaries, project_rows)


def map_single_project_summaries(
    summaries: Dict[str, Dict[str, object]],
    project_rows: Dict[str, List[Tuple[str, int]]],
) -> List[Dict[str, object]]:
    records = []
    for college_key, summary in summaries.items():
        projects = list(dict.fromkeys(project_rows.get(college_key, [])))
        if summary["project_count"] == 1 and len(projects) == 1:
            project_ref, project_page = projects[0]
            records.append({
                "project_ref": project_ref,
                "college_name": summary["college_name"],
                "sanctioned_amount": summary["sanctioned_amount"],
                "page_number": summary["page_number"],
                "project_page_number": project_page,
                "raw_table_row": summary["raw_table_row"],
            })
    return records


def merge_sanctioned_records(
    records: List[Dict[str, object]]
) -> Dict[str, Dict[str, object]]:
    """Deduplicate repeated references and reject conflicting source amounts."""
    merged: Dict[str, Dict[str, object]] = {}
    for record in records:
        project_ref = str(record["project_ref"])
        previous = merged.get(project_ref)
        amount = record["sanctioned_amount"]
        if previous and previous["sanctioned_amount"] != amount:
            raise ValueError(
                f"Conflicting sanctioned amounts for {project_ref}: "
                f"{previous['sanctioned_amount']} and {amount}"
            )
        if previous is None or (
            previous["sanctioned_amount"] is None and amount is not None
        ):
            merged[project_ref] = record
    return merged


def merge_sanctioned_and_budget_records(
    sanctioned_records: List[Dict[str, object]],
    budget_records: List[Dict[str, object]],
) -> List[Dict[str, object]]:
    """Keep explicit sanctioned amounts when present; otherwise use recommended budgets."""
    merged = merge_sanctioned_records(budget_records)
    for project_ref, record in merge_sanctioned_records(sanctioned_records).items():
        if record["sanctioned_amount"] is not None:
            merged[project_ref] = record
    return list(merged.values())
