import json

import pytest

from src.core.metrics import get_page_split
from src.dataset.end2end_dataset import End2EndDataset
from src.metrics.cal_metric import call_Edit_dist
from src.runtime.eval_report import build_metric_page_denominators


@pytest.mark.parametrize(
    "prediction", ["book.pdf_1.md", "book_1.mmd", "book_1.md", "book.pdf_1.jpeg.md"]
)
def test_jpeg_prediction_lookup(tmp_path, prediction):
    page = {
        "page_info": {"image_path": "book.pdf_1.jpeg"},
        "layout_dets": [
            {"category_type": "text_block", "anno_id": 1, "order": 1, "text": "example"}
        ],
        "extra": {"relation": []},
    }
    gt = tmp_path / "pages.json"
    gt.write_text(json.dumps([page]), encoding="utf-8")
    (tmp_path / prediction).write_text("example", encoding="utf-8")
    dataset = End2EndDataset(
        {
            "dataset": {
                "ground_truth": {"data_path": gt},
                "prediction": {"data_path": tmp_path},
                "match_workers": 1,
            }
        }
    )
    assert dataset.samples["text_block"][0]["pred"] == "example"


def test_page_metrics_keep_full_names_and_group_formula_indices(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "result").mkdir()
    samples = [
        {"img_id": "book_1.jpeg", "gt": "a", "pred": "a"},
        {"img_id": "book_1.jpeg_0", "gt": "bc", "pred": "bc"},
        {"img_id": "book_2.JPG", "gt": "defgh", "pred": "xxxxx"},
    ]
    page_info = {"book_1.jpeg": {}, "book_2.JPG": {}}

    samples, result = call_Edit_dist(samples).evaluate(save_name="test")
    scores = json.loads((tmp_path / "result/test_per_page_edit.json").read_text())
    assert scores == {"book_1.jpeg": 0.0, "book_2.JPG": 1.0}
    assert result["Edit_dist"]["ALL_page_avg"] == 0.5
    assert get_page_split(samples, page_info)["Edit_dist"]["ALL"] == 0.5
    counts = build_metric_page_denominators(samples, expected_metrics=["Edit_dist"])
    assert counts["Edit_dist"]["ALL"] == 2
