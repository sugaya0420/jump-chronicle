"""Pure helpers for serialization-span segmentation (unit-tested with fixtures).

segment_span(labels, max_gap) partitions a serialization span into non-overlapping segments.
labels[i] for each issue in the span (in issue order):
  'P' = the work appears (regular episode) in that issue's contents
  'A' = contents exist for the issue but the work is not found
  'N' = no contents data for the issue
Rules:
  * A-runs of length <= max_gap that lie between two P are folded into the serialization segment.
  * longer A-runs (including one that continues to the end of the span) become 'unknown_absent'.
  * N-runs become 'unknown_no_contents' and always split segments (never treated as non-publication).
  * a short A-run touching an N-run or a span edge is NOT folded (cannot be bridged by evidence).
Returns list of (kind, start_index, end_index) with kind in {'serialization', 'unknown_absent', 'unknown_no_contents'}.
"""
from __future__ import annotations


def _runs(labels):
    out, i = [], 0
    while i < len(labels):
        j = i
        while j + 1 < len(labels) and labels[j + 1] == labels[i]:
            j += 1
        out.append([labels[i], i, j])
        i = j + 1
    return out


def segment_span(labels: list[str], max_gap: int) -> list[tuple[str, int, int]]:
    runs = _runs(labels)
    for k, r in enumerate(runs):
        if r[0] == "A" and (r[2] - r[1] + 1) <= max_gap and 0 < k < len(runs) - 1 \
                and runs[k - 1][0] == "P" and runs[k + 1][0] == "P":
            r[0] = "P"
    merged = []
    for r in runs:
        if merged and merged[-1][0] == r[0]:
            merged[-1][2] = r[2]
        else:
            merged.append(list(r))
    kind = {"P": "serialization", "A": "unknown_absent", "N": "unknown_no_contents"}
    return [(kind[r[0]], r[1], r[2]) for r in merged]
