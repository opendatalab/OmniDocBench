"""Regression tests for RecognitionTableDataset ground-truth and prediction roles."""

import json

from src.dataset.table_dataset import RecognitionTableDataset


def test_recognition_table_dataset_preserves_gt_and_pred_roles(tmp_path):
    gt_path = tmp_path / "gt.json"
    pred_path = tmp_path / "pred.json"

    gt_records = [
        {
            "image_path": "sample_001.png",
            "page_image_name": "page_001.png",
            "html": "<table><tr><td>GT_MARKER</td></tr></table>",
            "attribute": {"language": "english"},
        }
    ]
    pred_records = [
        {
            "image_path": "sample_001.png",
            "page_image_name": "page_001.png",
            "html": "<table><tr><td>PRED_MARKER</td></tr></table>",
        }
    ]

    gt_path.write_text(json.dumps(gt_records), encoding="utf-8")
    pred_path.write_text(json.dumps(pred_records), encoding="utf-8")

    cfg = {
        "dataset": {
            "ground_truth": {"data_path": str(gt_path)},
            "prediction": {"data_path": str(pred_path), "table_format": "html"},
        }
    }
    dataset = RecognitionTableDataset(cfg)

    assert len(dataset.samples) == 1
    sample = dataset[0]
    assert "GT_MARKER" in sample["gt"]
    assert "PRED_MARKER" not in sample["gt"]
    assert "PRED_MARKER" in sample["pred"]
    assert "GT_MARKER" not in sample["pred"]
    assert sample["img_id"] == "page_001.png"
    assert sample["gt_attribute"] == [{"language": "english"}]
