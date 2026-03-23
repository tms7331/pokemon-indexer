from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


GRADE_RE = re.compile(r"\bpsa\s*([1-9]|10)\b", re.IGNORECASE)
CARD_NUMBER_RE = re.compile(r"\b(\d{1,3})/(\d{1,3})\b")
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

VARIANT_CONFLICT_TOKENS: dict[str, set[str]] = {
    "shadowless": {"shadowless"},
    "holo": {"reverse holo", "reverse", "1st edition", "first edition", "japanese", "jp"},
    "standard": {"shadowless", "1st edition", "first edition", "japanese", "jp"},
}


@dataclass(frozen=True)
class TitleValidation:
    matched: bool
    ambiguous: bool
    notes: str
    candidate_card_ids: list[int]


def normalize_title(value: str) -> str:
    return NON_ALNUM_RE.sub(" ", value.lower()).strip()


def extract_psa_grade(title: str) -> int | None:
    match = GRADE_RE.search(title)
    if match is None:
        return None
    return int(match.group(1))


def title_contains_number(title: str, card_number: str) -> bool:
    normalized = normalize_title(title)
    exact = card_number.lower()
    if exact in normalized:
        return True
    match = CARD_NUMBER_RE.search(card_number)
    if match is None:
        return False
    return match.group(1) in normalized


def validate_title_for_card(
    *,
    title: str,
    expected_grade: int,
    target_card: dict[str, Any],
    related_cards: list[dict[str, Any]],
) -> TitleValidation:
    normalized = normalize_title(title)
    grade = extract_psa_grade(title)
    if grade != expected_grade:
        return TitleValidation(
            matched=False,
            ambiguous=False,
            notes=f"Title grade {grade!r} did not match expected PSA {expected_grade}.",
            candidate_card_ids=[],
        )

    name_tokens = [token for token in normalize_title(str(target_card["name"])).split() if len(token) > 2]
    set_tokens = [token for token in normalize_title(str(target_card["set_name"])).split() if len(token) > 2]
    matching_name_tokens = [token for token in name_tokens if token in normalized]
    matching_set_tokens = [token for token in set_tokens if token in normalized]
    has_number = title_contains_number(title, str(target_card["card_number"]))

    if not matching_name_tokens:
        return TitleValidation(
            matched=False,
            ambiguous=False,
            notes="Card name tokens were missing from the title.",
            candidate_card_ids=[],
        )

    variant = str(target_card["variant"])
    conflicting_tokens = [
        token for token in VARIANT_CONFLICT_TOKENS.get(variant, set()) if token in normalized
    ]
    if conflicting_tokens:
        return TitleValidation(
            matched=False,
            ambiguous=True,
            notes=f"Conflicting variant tokens detected: {', '.join(conflicting_tokens)}.",
            candidate_card_ids=[candidate["id"] for candidate in related_cards],
        )

    if len(matching_name_tokens) < max(1, min(2, len(name_tokens))):
        return TitleValidation(
            matched=False,
            ambiguous=False,
            notes="Not enough card name evidence in the title.",
            candidate_card_ids=[],
        )

    if not matching_set_tokens and not has_number:
        return TitleValidation(
            matched=False,
            ambiguous=True,
            notes="Card name matched, but set name and card number evidence were both missing.",
            candidate_card_ids=[candidate["id"] for candidate in related_cards],
        )

    return TitleValidation(
        matched=True,
        ambiguous=False,
        notes="Matched target card and grade with sufficient set/number evidence.",
        candidate_card_ids=[target_card["id"]],
    )
