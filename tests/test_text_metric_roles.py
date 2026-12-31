"""BLEU and METEOR must score the model output against the ground truth, not the reverse."""

import pytest

from src.metrics import cal_metric


class _RecordingMetric:
    def __init__(self, key):
        self.key = key
        self.calls = []

    def compute(self, predictions, references):
        self.calls.append((predictions, references))
        return {self.key: 0.0}


@pytest.mark.parametrize(("metric_cls", "key"), [(cal_metric.call_BLEU, "bleu"), (cal_metric.call_METEOR, "meteor")])
def test_model_output_is_the_prediction_and_ground_truth_the_reference(monkeypatch, metric_cls, key):
    recorder = _RecordingMetric(key)
    monkeypatch.setattr(cal_metric.evaluate, "load", lambda *args, **kwargs: recorder)
    monkeypatch.setattr(cal_metric.random, "randint", lambda *args: 1)
    samples = [{"gt": "the ground truth text", "pred": "the model output"}]

    metric_cls(samples).evaluate()

    predictions, references = recorder.calls[0]
    assert predictions == ["the model output"]
    assert references == ["the ground truth text"]
