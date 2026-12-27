"""Bounded field-aware windows across all pages; no retrieval service."""

import re


def select_context(
    pages: list[str], fields: list[str], patterns: dict[str, str], limit: int
) -> dict[int, str]:
    lines = {n: page.splitlines() for n, page in enumerate(pages, 1)}
    if sum(map(len, pages)) <= limit:
        return dict(enumerate(pages, 1))
    windows = []
    for field in fields:
        for page, rows in lines.items():
            for i, line in enumerate(rows):
                if re.search(patterns[field], line, re.I):
                    windows.append((field, page, max(0, i - 2), min(len(rows), i + 4)))
    # Round-robin fields and pages so an early verbose page cannot consume
    # the entire budget before later-page candidates are considered.
    windows.sort(key=lambda w: (w[2], fields.index(w[0]), w[1]))
    selected: dict[int, set[int]] = {}
    used = 0
    for _, page, start, end in windows:
        indexes = set(range(start, end)) - selected.get(page, set())
        cost = sum(len(lines[page][i]) + 1 for i in indexes)
        if used + cost <= limit:
            selected.setdefault(page, set()).update(indexes)
            used += cost
    if not selected:
        allowance = max(1, limit // max(1, len(pages)))
        return {n: page[:allowance] for n, page in enumerate(pages, 1)}
    result = {}
    for page, indexes in selected.items():
        pieces = []
        previous = -2
        for i in sorted(indexes):
            if i != previous + 1:
                pieces.append("[excerpt break]")
            pieces.append(lines[page][i])
            previous = i
        result[page] = "\n".join(pieces)
    # Markers are overhead too. Never silently exceed the configured cap.
    if sum(map(len, result.values())) > limit:
        return {n: text[: max(1, limit // len(result))] for n, text in result.items()}
    return result
