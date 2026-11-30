"""Strict template-variable validation and anti-clause-injection guard.

Core Safety Principle:
Dastavez strictly populates designated template variables into pre-approved
Madhya Pradesh legal boilerplate templates. It NEVER permits arbitrary keys,
Jinja2 control syntax, HTML/script injection, or unverified free-form legal
clauses inside template values.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from backend.schemas import (
    DOCUMENT_SCHEMA_MAP,
    REQUIRED_FOR_FINAL_PRINT,
    StrictSchema,
)

# Disallow Jinja2 delimiters or HTML/script tags in any user-supplied field
_FORBIDDEN_MARKUP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\{\{|\}\}|\{%|%\}"),
    re.compile(r"<\s*/?\s*(script|iframe|object|embed|style|link|meta)\b", re.IGNORECASE),
    re.compile(r"<\s*[a-zA-Z][^>]*>"),
)

# Reject attempts to smuggle custom legal clauses into scalar fields
_FORBIDDEN_CLAUSE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(whereas|notwithstanding\s+anything|hereby\s+covenants?|indemnify\s+and\s+hold\s+harmless)\b", re.IGNORECASE),
    re.compile(r"\b(clause\s+\d+|article\s+\d+|arbitration\s+shall\s+be\s+conducted)\b", re.IGNORECASE),
)


class TemplateValidationError(ValueError):
    """Raised when input data violates template variable whitelist or safety rules."""


def get_allowed_fields(document_type: str) -> set[str]:
    """Return the exact set of whitelisted variable names for a document type."""
    schema_cls = DOCUMENT_SCHEMA_MAP.get(document_type)
    if schema_cls is None:
        raise TemplateValidationError(f"Unsupported document type: {document_type!r}")
    return set(schema_cls.model_fields.keys())


def _sanitize_scalar_value(field_name: str, value: Any) -> Any:
    """Validate an individual field value against markup and clause-injection guards."""
    if not isinstance(value, str):
        return value

    cleaned = " ".join(value.split())
    for pattern in _FORBIDDEN_MARKUP_PATTERNS:
        if pattern.search(cleaned):
            raise TemplateValidationError(
                f"Field '{field_name}' contains disallowed template or HTML syntax."
            )

    for pattern in _FORBIDDEN_CLAUSE_PATTERNS:
        if pattern.search(cleaned):
            raise TemplateValidationError(
                f"Field '{field_name}' appears to contain a custom legal clause. "
                "Dastavez only populates designated factual variables into pre-approved templates."
            )

    return cleaned


def validate_template_fields(
    document_type: str,
    raw_fields: dict[str, Any],
    *,
    strict_required: bool = False,
) -> tuple[dict[str, Any], list[str]]:
    """Validate and sanitize fields strictly against the pre-approved schema.

    Args:
        document_type: Target MP legal document identifier.
        raw_fields: Candidate dictionary of field names and values.
        strict_required: If True, raise an error if core mandatory fields are empty.

    Returns:
        Tuple of ``(validated_dict, missing_recommended_keys)``.

    Raises:
        TemplateValidationError: On unknown keys, invalid types, markup, or clause injection.
    """
    schema_cls: type[StrictSchema] | None = DOCUMENT_SCHEMA_MAP.get(document_type)
    if schema_cls is None:
        raise TemplateValidationError(f"Unsupported document type: {document_type!r}")

    if not isinstance(raw_fields, dict):
        raise TemplateValidationError("Fields payload must be a JSON object.")

    allowed = set(schema_cls.model_fields.keys())
    unknown_keys = sorted(set(raw_fields.keys()) - allowed)
    if unknown_keys:
        raise TemplateValidationError(
            "Unapproved template variable(s) rejected: "
            + ", ".join(unknown_keys)
            + ". Only designated schema placeholders may be populated."
        )

    sanitized_input: dict[str, Any] = {}
    for key, val in raw_fields.items():
        if val is None:
            continue
        sanitized_input[key] = _sanitize_scalar_value(key, val)

    try:
        validated_model = schema_cls.model_validate(sanitized_input)
    except ValidationError as exc:
        errors = "; ".join(
            f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        )
        raise TemplateValidationError(f"Schema validation failed: {errors}") from exc

    validated_dict = validated_model.model_dump()

    # Check missing recommended fields
    missing_recommended: list[str] = []
    for req_key in REQUIRED_FOR_FINAL_PRINT.get(document_type, []):
        val = validated_dict.get(req_key)
        if val is None or (isinstance(val, str) and not val.strip()):
            missing_recommended.append(req_key)

    if strict_required and missing_recommended:
        raise TemplateValidationError(
            "Missing required fields for finalized document: "
            + ", ".join(missing_recommended)
        )

    return validated_dict, missing_recommended


def format_inr(amount: float | int | None) -> str:
    """Format a numeric amount using the Indian numbering system (e.g., 1,50,000)."""
    if amount is None:
        return ""
    num = int(round(float(amount)))
    if num < 0:
        return f"-{format_inr(abs(num))}"
    s = str(num)
    if len(s) <= 3:
        return s
    last_three = s[-3:]
    rest = s[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last_three


_ONES = (
    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
)
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _two_digits_to_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    return _TENS[tens] + (f" {_ONES[ones]}" if ones else "")


def _three_digits_to_words(n: int) -> str:
    hundreds, rem = divmod(n, 100)
    parts: list[str] = []
    if hundreds:
        parts.append(f"{_ONES[hundreds]} Hundred")
    if rem:
        parts.append(_two_digits_to_words(rem))
    return " ".join(parts)


def inr_to_words(amount: float | int | None) -> str:
    """Convert an INR amount to Indian English words (Lakh/Crore system)."""
    if amount is None:
        return ""
    num = int(round(float(amount)))
    if num == 0:
        return "Rupees Zero Only"
    if num < 0:
        return f"Minus {inr_to_words(abs(num))}"

    parts: list[str] = []
    crores, num = divmod(num, 10_000_000)
    lakhs, num = divmod(num, 100_000)
    thousands, num = divmod(num, 1_000)
    remainder = num

    if crores:
        parts.append(f"{_three_digits_to_words(crores)} Crore")
    if lakhs:
        parts.append(f"{_two_digits_to_words(lakhs)} Lakh")
    if thousands:
        parts.append(f"{_two_digits_to_words(thousands)} Thousand")
    if remainder:
        parts.append(_three_digits_to_words(remainder))

    return f"Rupees {' '.join(parts)} Only"
