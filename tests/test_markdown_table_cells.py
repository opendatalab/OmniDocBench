import pytest
from bs4 import BeautifulSoup

from src.core.preprocess import md_tex_filter


def _rows(markdown):
    (table,) = md_tex_filter(markdown)["html_table"]
    rows = BeautifulSoup(table["content"], "html.parser").find_all("tr")
    return [[cell.get_text(strip=True) for cell in row.find_all("td")] for row in rows]


def test_markdown_cells_with_colons_and_dashes():
    markdown = """| Start: UTC | Link | Note |
| :--- | :---: | ---: |
| 09:30 | https://example.org | A---B |
| 10:45 | --- | 3:2 |"""
    assert _rows(markdown) == [
        ["Start: UTC", "Link", "Note"],
        ["09:30", "https://example.org", "A---B"],
        ["10:45", "---", "3:2"],
    ]


def test_only_the_header_delimiter_is_skipped():
    markdown = "| A | B |\n| --- | --- |\n| --- | --- |\n| 1 | 2 |"
    assert _rows(markdown) == [["A", "B"], ["---", "---"], ["1", "2"]]


def test_all_cells_must_form_a_delimiter():
    markdown = "| A | B |\n| --- | value |\n| 1 | 2 |"
    assert _rows(markdown) == [["A", "B"], ["---", "value"], ["1", "2"]]


@pytest.mark.parametrize(("first", "rest"), [("  ", "  "), ("> ", "> "), ("- ", "  ")])
def test_prefixed_rows_with_short_delimiters(first, rest):
    markdown = f"{first}| A | B |\n{rest}| - | -- |\n{rest}| 1 | 2 |"
    assert _rows(markdown) == [["A", "B"], ["1", "2"]]
