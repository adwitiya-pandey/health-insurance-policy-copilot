from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

IDENTIFIER_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE),
    re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)"),
    re.compile(r"(?<!\d)\d{12}(?!\d)"),
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE),
)


@dataclass(frozen=True)
class IdentifierScreening:
    safe_to_store: bool
    pattern_categories: tuple[str, ...]


class IdentifierDetectedError(ValueError):
    def __init__(self) -> None:
        super().__init__("Input may contain a direct identifier. Remove it and use de-identified facts.")


def screen_text(text: str) -> IdentifierScreening:
    categories = []
    labels = ("email", "phone", "12_digit_identifier", "pan_like_identifier")
    for label, pattern in zip(labels, IDENTIFIER_PATTERNS, strict=True):
        if pattern.search(text):
            categories.append(label)
    return IdentifierScreening(not categories, tuple(categories))


def require_deidentified_text(text: str) -> None:
    if not screen_text(text).safe_to_store:
        raise IdentifierDetectedError()
