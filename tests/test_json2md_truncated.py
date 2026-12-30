import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "json2md.py"


@pytest.mark.parametrize(
    ("edges", "expected"),
    [
        ([(0, 5), (5, 14)], "甲乙丙\n\n丁"),
        ([(14, 9), (5, 0), (5, 14)], "甲乙丙丁"),
        ([(0, 5), (5, 0), (0, 5), (14, 9)], "甲乙\n\n丙丁"),
        ([(0, 5), (14, 9)], "甲乙\n\n丙丁"),
    ],
    ids=["chain", "late-bridge", "repeated-edges", "separate-paragraphs"],
)
def test_export_truncated_paragraphs(tmp_path, monkeypatch, edges, expected):
    demo = tmp_path / "demo_data" / "omnidocbench_demo"
    (demo / "images").mkdir(parents=True)
    Image.new("RGB", (1, 1)).save(demo / "images" / "page.jpg")
    page = {
        "page_info": {"image_path": "page.jpg"},
        "layout_dets": [
            {"anno_id": i, "order": order, "category_type": "text_block", "text": text}
            for i, order, text in [(14, 3, "丙"), (0, 1, "甲"), (9, 4, "丁"), (5, 2, "乙")]
        ],
        "extra": {
            "relation": [
                {"relation_type": "truncated", "source_anno_id": a, "target_anno_id": b}
                for a, b in edges
            ]
        },
    }
    page["extra"]["relation"].append(
        {"relation_type": "parent_son", "source_anno_id": 5, "target_anno_id": 14}
    )
    (demo / "OmniDocBench_demo.json").write_text(json.dumps([page]), encoding="utf-8")
    (tmp_path / "tools").mkdir()
    monkeypatch.chdir(tmp_path / "tools")
    # Keep language detection independent of the optional langid model.
    monkeypatch.setitem(sys.modules, "langid", SimpleNamespace(classify=lambda _: ("zh", 1.0)))
    runpy.run_path(str(SCRIPT))

    assert (demo / "mds" / "page.md").read_text(encoding="utf-8") == expected + "\n\n"
