import json

import pytest

from src.core.matching import match_gt2pred_quick
from src.dataset import End2EndDataset


def _match(ground_truth, predictions):
    gt_items = [
        {"category_type": category, "text": text, "order": i}
        for i, (category, text) in enumerate(ground_truth, start=1)
    ]
    return _match_items(gt_items, predictions)


def _match_items(gt_items, predictions):
    pred_items = [
        {
            "category_type": "text_all",
            "content": text,
            "position": [i * 30, i * 30 + len(text)],
        }
        for i, text in enumerate(predictions)
    ]
    rows = match_gt2pred_quick(gt_items, pred_items, "text_all", "page.jpg")
    return {row["gt_category_type"]: row for row in rows if row["gt_category_type"]}


@pytest.mark.parametrize(
    ("body", "prediction", "expected_edit"),
    [
        ("Annual Report 2026", "Annual Report 2026", 0),
        ("Annual Report 2025", "Annual Report 2025", 0),
        ("Annual Report 2026", "Annual Report 2027", 1 / 16),
    ],
)
def test_header_leaves_a_matching_prediction_for_the_body(
    body, prediction, expected_edit
):
    header = "Annual Report 2025"
    rows = _match([("header", header), ("text_block", body)], [header, prediction])

    assert rows["header"]["pred_idx"] == [0]
    assert rows["text_block"]["pred_idx"] == [1]
    assert rows["text_block"]["pred_position"] == 30
    assert rows["text_block"]["pred"] == prediction
    assert rows["text_block"]["edit"] == expected_edit


def test_repeated_footer_does_not_move_the_title_after_the_body():
    rows = _match(
        [("title", "Overview"), ("text_block", "Details"), ("footer", "Overview")],
        ["Overview", "Details", "Overview"],
    )

    assert rows["title"]["pred_idx"] == [0]
    assert rows["text_block"]["pred_idx"] == [1]
    assert rows["footer"]["pred_idx"] == [2]


@pytest.mark.parametrize(
    ("category", "text", "margin", "margin_index", "y_step"),
    [
        ("title", "Overview", "footer", 2, None),
        ("title", "第二章  中西比较美术学本体论", "footer", 2, 100),
        ("text_block", "All rights reserved by the publisher. " * 3, "footer", 2, 100),
        ("text_block", "Introduction", "footer", 2, None),
        ("text_block", "Source note", "page_footnote", 2, None),
        ("text_block", "42", "page_number", 2, None),
        ("text_block", "42", "page_number", 0, 100),
        ("title", "Overview", "header", 0, None),
        ("title", "Overview", "header", 0, 0),
    ],
)
def test_unordered_margin_preserves_text_and_reading_order(
    tmp_path, category, text, margin, margin_index, y_step
):
    items = [
        {"category_type": category, "text": text, "order": 1},
        {"category_type": "text_block", "text": "Chapter details", "order": 2},
    ]
    items.insert(margin_index, {"category_type": margin, "text": text, "order": None})
    for i, item in enumerate(items):
        item["anno_id"] = i
        if y_step is not None:
            y = i * y_step
            item["poly"] = [0, y, 200, y, 200, y + 20, 0, y + 20]

    page = {
        "layout_dets": items,
        "extra": {"relation": []},
        "page_info": {"image_path": "page.jpg"},
    }
    gt_path = tmp_path / "gt.json"
    gt_path.write_text(json.dumps([page]))
    (tmp_path / "page.md").write_text(
        "\n\n".join(item["text"] for item in items), encoding="utf-8"
    )
    dataset = End2EndDataset(
        {
            "dataset": {
                "ground_truth": {"data_path": gt_path},
                "prediction": {"data_path": tmp_path},
                "match_workers": 1,
            }
        }
    )

    rows = dataset.samples["text_block"].samples
    order = dataset.samples["reading_order"][0]
    assert order["pred"] == order["gt"] == [1, 2]
    assert order["edit"] == 0
    assert [row["edit"] for row in rows] == [0, 0]
    assert [row["pred_idx"] for row in rows] == [
        [i] for i, item in enumerate(items) if item["order"]
    ]


def test_explicit_order_takes_precedence_over_category_and_input_order():
    rows = _match_items(
        [
            {"category_type": "header", "text": "Overview", "order": 3},
            {"category_type": "title", "text": "Overview", "order": 1},
            {"category_type": "text_block", "text": "Details", "order": 2},
        ],
        ["Overview", "Details", "Overview"],
    )
    assert rows["title"]["pred_idx"] == [0]
    assert rows["header"]["pred_idx"] == [2]


def test_filtered_empty_line_does_not_shift_footer_metadata():
    rows = _match_items(
        [
            {"category_type": "header", "text": "", "order": 1},
            {"category_type": "footer", "text": "Overview", "order": None},
            {"category_type": "title", "text": "Overview", "order": 2},
        ],
        ["Overview", "Overview"],
    )
    assert rows["title"]["pred_idx"] == [0]
    assert rows["footer"]["pred_idx"] == [1]


def test_missing_header_does_not_take_an_exact_body_match():
    body = "Annual Report 2026"
    rows = _match([("header", "Annual Report 2025"), ("text_block", body)], [body])

    assert rows["header"]["pred_idx"] == [""]
    assert rows["text_block"]["pred_idx"] == [0]


def test_two_ignored_rows_cannot_claim_the_same_prediction():
    rows = _match(
        [("header", "Chapter 11"), ("footer", "Chapter 12"), ("text_block", "Summary")],
        ["Summary", "Chapter 12"],
    )

    assert rows["header"]["pred_idx"] == [""]
    assert rows["footer"]["pred_idx"] == [1]
    assert rows["text_block"]["pred_idx"] == [0]


@pytest.mark.parametrize(
    ("header", "prediction", "expected"),
    [("ABCDE", "ABCDF", [0]), ("ABCD", "ABCF", [""])],
)
def test_ignored_match_keeps_the_strict_distance_cutoff(header, prediction, expected):
    rows = _match(
        [("header", header), ("text_block", "Summary")], [prediction, "Summary"]
    )

    assert rows["header"]["pred_idx"] == expected
    assert rows["text_block"]["pred_idx"] == [1]
