"""Offline paired STT evaluation. See docs/STT_COMPARISON.md for the JSONL format."""

import json
import math
import re
import sys
import unicodedata
from collections import defaultdict


def tokens(text, language):
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    words = re.findall(r"[^\W_]+(?:'[^\W_]+)*", normalized)
    return list("".join(words)) if language == "zh" else words


def edits(reference, actual):
    """Levenshtein distance in the supplied language's scoring units."""
    row = list(range(len(actual) + 1))
    for i, expected in enumerate(reference, 1):
        previous, row = row, [i]
        for j, received in enumerate(actual, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j-1] + (expected != received)))
    return row[-1]


def compare(lines):
    """Only print aggregate counts, never clips, IDs, transcripts or provider secrets."""
    seen = set()
    groups = defaultdict(list)
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            clip, language, condition = row["id"], row["lang"], row["condition"]
            if not isinstance(clip, str) or not clip.strip() or clip in seen:
                raise ValueError
            seen.add(clip)
            if language not in {"en", "es", "it", "fr", "zh", "de"}:
                raise ValueError
            reference = tokens(row["reference"], language)
            if condition not in {"normal", "quiet", "silence"} or bool(reference) == (condition == "silence"):
                raise ValueError
            for model in ("baseline", "candidate"):
                text, ms = row[model]["text"], row[model]["ms"]
                if type(ms) not in (int, float) or not math.isfinite(ms) or ms < 0:
                    raise ValueError
                actual = [] if text is None else tokens(text, language)
                groups[language, condition, model].append((reference, actual, ms, text is None))
        except (ValueError, KeyError, TypeError, OverflowError):
            raise ValueError(f"Некорректная или повторная запись в строке {number}") from None
    if not groups:
        raise ValueError("Нет записей для сравнения")

    for (lang, condition, model), pairs in sorted(groups.items()):
        times = sorted(ms for _, _, ms, _ in pairs)
        report = dict(lang=lang, condition=condition, model=model, clips=len(pairs),
                      errors=sum(error for _, _, _, error in pairs),
                      p50_ms=times[math.ceil(0.50 * len(times)) - 1],
                      p95_ms=times[math.ceil(0.95 * len(times)) - 1])
        if condition == "silence":
            report["false_speech"] = sum(bool(actual) for _, actual, _, _ in pairs)
        else:
            total = sum(len(ref) for ref, *_ in pairs)
            mistakes = sum(edits(ref, actual) for ref, actual, *_ in pairs)
            report["empty_replies"] = sum(not actual and not failed for _, actual, _, failed in pairs)
            report["cer" if lang == "zh" else "wer"] = round(mistakes / total, 4)
        yield report


if __name__ == "__main__":
    try:
        for summary in compare(sys.stdin):
            print(json.dumps(summary, ensure_ascii=False))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
