import json

import pytest

from src.core.preprocess.extract import md_tex_filter
from src.dataset.end2end_dataset import End2EndDataset


@pytest.mark.parametrize("separator", ["\n", "\n\n"])
def test_block_offsets_include_line_separators(separator):
    parts = ["First paragraph", "第二段", "Last paragraph"]
    markdown = separator.join(parts)
    blocks = md_tex_filter(markdown)["text_all"]
    assert [item["content"] for item in blocks] == parts
    for item in blocks:
        start, end = item["position"]
        assert markdown[start:end] == item["content"]


def test_reading_order_keeps_formula_before_final_paragraph(tmp_path):
    paragraphs = [f"Paragraph number {i} of this synthetic page." for i in range(12)]
    formula = "E = m c^{2}"
    tail = "Closing paragraph after the displayed equation."
    markdown = "\n\n".join([*paragraphs, f"$${formula}$$", tail])
    layout = []
    for order, text in enumerate([*paragraphs, formula, tail], start=1):
        top = 50 * order
        item = {
            "anno_id": order, "order": order, "ignore": False, "attribute": {},
            "poly": [0, top, 500, top, 500, top + 40, 0, top + 40],
        }
        if text == formula:
            item.update(category_type="equation_isolated", latex=text)
        else:
            item.update(category_type="text_block", text=text)
        layout.append(item)

    page = {
        "layout_dets": layout, "extra": {"relation": []},
        "page_info": {
            "page_attribute": {"data_source": "synthetic", "language": "english",
                               "layout": "single_column", "special_issue": []},
            "page_no": 0, "height": 1000, "width": 500, "image_path": "page.jpg",
        },
    }
    gt = tmp_path / "gt.json"
    gt.write_text(json.dumps([page]), encoding="utf-8")
    (tmp_path / "page.md").write_text(markdown, encoding="utf-8")

    dataset = End2EndDataset({"dataset": {
        "ground_truth": {"data_path": str(gt)},
        "prediction": {"data_path": str(tmp_path)},
        "match_method": "quick_match", "match_workers": 1,
    }})
    order, = dataset.samples["reading_order"].samples
    assert order["gt"] == order["pred"] == list(range(1, 15))
    assert order["edit"] == 0.0
