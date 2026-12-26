import json
from pathlib import Path
import runpy

import pytest

compare = runpy.run_path(str(Path(__file__).resolve().parents[2] / "qa" / "compare_stt.py"))["compare"]


def sample(clip, reference, a, b, *, condition="quiet", lang="en"):
    return json.dumps({"id": clip, "lang": lang, "condition": condition, "reference": reference,
                       "baseline": {"text": a, "ms": 750}, "candidate": {"text": b, "ms": 815}})


def test_comparison_counts_noise_errors_and_missing_endings_without_echoing_text():
    rows = list(compare([
        sample("a", "Two teas please", "Two teas.", "Two teas, please!"),
        sample("b", "Hello", "", None),
        sample("c", "", "Noise.", "", condition="silence"),
        sample("d", "你好！", "你", "你好", lang="zh"),
    ]))
    assert len(rows) == 6 and "teas" not in repr(rows)
    assert rows[0]["wer"] == 0.5 and rows[0]["empty_replies"] == 1
    assert rows[1]["wer"] == 0.25 and rows[1]["errors"] == 1 and rows[1]["p95_ms"] == 815
    assert rows[2]["false_speech"] == 1 and rows[3]["false_speech"] == 0
    assert rows[4]["cer"] == 0.5 and rows[5]["cer"] == 0


def test_missing_side_or_duplicate_clip_rejected():
    valid = sample("a", "Hello", "Hello", "")
    for lines in ([], [valid, valid], [valid, "{}"], [sample("b", "", "Hi", "")]):
        with pytest.raises(ValueError):
            list(compare(lines))
