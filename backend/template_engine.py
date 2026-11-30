"""Sandboxed Jinja2 template engine for pre-approved MP legal templates.

Enforces two guarantees:
1. Only pre-stored templates in ``backend/templates/`` can be rendered.
2. Every template placeholder (across English, Hindi, and Marathi templates)
   must exist in the document's validated schema (verified via
   ``jinja2.meta.find_undeclared_variables``), ensuring no unvalidated variable
   or dynamic clause injection is possible.
"""

from __future__ import annotations

from typing import Any

from jinja2 import FileSystemLoader, StrictUndefined, meta
from jinja2.sandbox import SandboxedEnvironment

from backend.config import SUPPORTED_DOCUMENT_TYPES, TEMPLATES_DIR, SupportedLanguage
from backend.validator import (
    TemplateValidationError,
    format_inr,
    get_allowed_fields,
    inr_to_words,
    validate_template_fields,
)

# Built-in helper functions/filters exposed to templates (not user data variables)
_TEMPLATE_HELPER_NAMES = frozenset({"format_inr", "inr_to_words", "placeholder"})


def _placeholder_filter(value: Any, fallback: str = "[________________]") -> str:
    """Display a clean legal blank line when an optional field is not yet filled."""
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


class LegalTemplateEngine:
    """Renders validated fields into pre-approved Madhya Pradesh legal templates."""

    def __init__(self) -> None:
        self.env = SandboxedEnvironment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=True,
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.env.filters["format_inr"] = format_inr
        self.env.filters["inr_to_words"] = inr_to_words
        self.env.filters["placeholder"] = _placeholder_filter
        self.verify_template_integrity()

    def verify_template_integrity(self) -> None:
        """Verify every localized template only references designated schema variables."""
        for doc_type, doc_meta in SUPPORTED_DOCUMENT_TYPES.items():
            allowed = get_allowed_fields(doc_type)
            templates_by_lang: dict[str, str] = doc_meta.get("templates") or {
                "en": doc_meta["template_file"]
            }
            for template_name in templates_by_lang.values():
                source, _, _ = self.env.loader.get_source(self.env, template_name)
                parsed = self.env.parse(source)
                referenced = meta.find_undeclared_variables(parsed) - _TEMPLATE_HELPER_NAMES
                undeclared = referenced - allowed
                if undeclared:
                    raise TemplateValidationError(
                        f"Template '{template_name}' references unapproved variables: {sorted(undeclared)}"
                    )

    def render(
        self,
        document_type: str,
        raw_fields: dict[str, Any],
        *,
        output_language: SupportedLanguage = "en",
        strict_required: bool = False,
    ) -> tuple[str, dict[str, Any], list[str]]:
        """Validate inputs and render the pre-approved localized Jinja2 template.

        Returns:
            Tuple of ``(rendered_html, validated_fields, missing_recommended)``.
        """
        doc_meta = SUPPORTED_DOCUMENT_TYPES.get(document_type)
        if doc_meta is None:
            raise TemplateValidationError(f"Unsupported document type: {document_type!r}")

        templates_by_lang: dict[str, str] = doc_meta.get("templates") or {
            "en": doc_meta["template_file"]
        }
        template_file = templates_by_lang.get(output_language)
        if template_file is None:
            raise TemplateValidationError(f"Unsupported output language: {output_language!r}")

        validated_fields, missing_recommended = validate_template_fields(
            document_type,
            raw_fields,
            strict_required=strict_required,
        )
        template = self.env.get_template(template_file)
        html = template.render(**validated_fields)
        return html, validated_fields, missing_recommended
