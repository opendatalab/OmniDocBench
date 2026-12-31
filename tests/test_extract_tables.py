"""Regression tests for table boundary offsets in extract_tabular and extract_html_table."""

from src.core.preprocess import extract


class TestExtractTabularOffsets:
    def test_does_not_consume_trailing_character(self):
        table = r"\begin{tabular}{cc}a&b\end{tabular}"
        text = table + "Next paragraph"

        tables, positions = extract.extract_tabular(text)

        assert tables == [table]
        assert positions == [(0, len(table))]
        assert text[positions[0][1] :] == "Next paragraph"

    def test_end_position_within_bounds_at_eof(self):
        table = r"\begin{tabular}{c}1\end{tabular}"

        tables, positions = extract.extract_tabular(table)

        assert tables == [table]
        assert positions == [(0, len(table))]

    def test_adjacent_tabular_environments_both_extracted(self):
        first = r"\begin{tabular}{c}1\end{tabular}"
        second = r"\begin{tabular}{c}2\end{tabular}"
        text = first + second

        tables, positions = extract.extract_tabular(text)

        assert tables == [first, second]
        assert positions == [(0, len(first)), (len(first), len(text))]

    def test_nested_tabular_and_unclosed_outer_recovery(self):
        nested = r"\begin{tabular}{c}\begin{tabular}{c}x\end{tabular}\end{tabular}"
        tables, positions = extract.extract_tabular(nested + "Tail")
        assert tables == [nested]
        assert positions == [(0, len(nested))]

        inner = r"\begin{tabular}{c}1\end{tabular}"
        unclosed = r"\begin{tabular}" + inner
        tables, positions = extract.extract_tabular(unclosed)
        assert tables == [inner]
        assert positions == [(len(r"\begin{tabular}"), len(unclosed))]

    def test_md_tex_filter_preserves_text_immediately_after_tabular(self, monkeypatch):
        monkeypatch.setattr(extract, "normalized_latex_table", lambda _: "")
        table = r"\begin{tabular}{cc}a&b\end{tabular}"
        content = table + "Next paragraph"

        result = extract.md_tex_filter(content)

        assert [item["content"] for item in result["latex_table"]] == [table]
        assert [item["content"] for item in result["text_all"]] == ["Next paragraph"]


class TestExtractHtmlTableOffsets:
    def test_empty_html_table_extracted(self):
        text = "<table></table>"

        tables, positions = extract.extract_html_table(text)

        assert tables == [text]
        assert positions == [(0, len(text))]

    def test_nested_bare_html_tables_keep_outer_closing_tag(self):
        text = "<table><table><tr><td>1</td></tr></table></table>"

        tables, positions = extract.extract_html_table(text)

        assert tables == [text]
        assert positions == [(0, len(text))]

    def test_unclosed_outer_html_table_recovers_valid_inner_table(self):
        inner = "<table><tr><td>1</td></tr></table>"
        text = "<table>" + inner

        tables, positions = extract.extract_html_table(text)

        assert tables == [inner]
        assert positions == [(len("<table>"), len(text))]

    def test_html_table_with_long_attributes_and_adjacent_table(self):
        first = '<table border="1" class="metrics" data-hint="<table"><tr><td>A</td><td>1</td></tr></table>'
        second = "<table><tr><td>B</td><td>2</td></tr></table>"
        text = first + second

        tables, positions = extract.extract_html_table(text)

        assert tables == [first, second]
        assert positions == [(0, len(first)), (len(first), len(text))]

    def test_unclosed_long_attribute_outer_table_recovers_inner(self):
        unclosed_open = '<table border="1" class="unclosed-outer" data-hint="<table">'
        inner = "<table><tr><td>1</td></tr></table>"
        text = unclosed_open + inner

        tables, positions = extract.extract_html_table(text)

        assert tables == [inner]
        assert positions == [(len(unclosed_open), len(text))]

    def test_md_tex_filter_does_not_leak_empty_or_nested_html_table_tags(self):
        empty_case = "Intro\n\n<table></table>\n\nOutro"
        res_empty = extract.md_tex_filter(empty_case)
        assert [item["content"] for item in res_empty["html_table"]] == ["<table></table>"]
        assert [item["content"] for item in res_empty["text_all"]] == ["Intro", "Outro"]

        nested_table = "<table><table><tr><td>1</td></tr></table></table>"
        nested_case = f"Intro\n\n{nested_table}\n\nOutro"
        res_nested = extract.md_tex_filter(nested_case)
        assert [item["content"] for item in res_nested["html_table"]] == [nested_table]
        assert [item["content"] for item in res_nested["text_all"]] == ["Intro", "Outro"]
