"""Tests for strict template variable validation and anti-clause-injection guards."""

import pytest

from backend.template_engine import LegalTemplateEngine
from backend.validator import (
    TemplateValidationError,
    format_inr,
    inr_to_words,
    validate_template_fields,
)


def test_template_integrity_passes():
    engine = LegalTemplateEngine()
    html, validated, _ = engine.render(
        "rental_agreement_mp",
        {"landlord_name": "Rajesh Sharma", "monthly_rent_inr": 15000},
    )
    assert "Rajesh Sharma" in html
    assert "15,000" in html
    assert "Rupees Fifteen Thousand Only" in html
    assert validated["landlord_name"] == "Rajesh Sharma"


def test_localized_templates_render_hi_and_mr():
    engine = LegalTemplateEngine()
    rental_hi, _, _ = engine.render(
        "rental_agreement_mp",
        {"landlord_name": "राजेश शर्मा", "monthly_rent_inr": 15000},
        output_language="hi",
    )
    assert "किरायानामा" in rental_hi
    assert "राजेश शर्मा" in rental_hi

    rental_mr, _, _ = engine.render(
        "rental_agreement_mp",
        {"landlord_name": "राजेश शर्मा", "monthly_rent_inr": 15000},
        output_language="mr",
    )
    assert "भाडेकरार" in rental_mr
    assert "राजेश शर्मा" in rental_mr

    sale_hi, _, _ = engine.render(
        "sale_deed_mp",
        {"seller_name": "महेश तिवारी", "sale_consideration_inr": 4500000},
        output_language="hi",
    )
    assert "संपूर्ण विक्रय पत्र" in sale_hi
    assert "45,00,000" in sale_hi

    sale_mr, _, _ = engine.render(
        "sale_deed_mp",
        {"seller_name": "महेश तिवारी", "sale_consideration_inr": 4500000},
        output_language="mr",
    )
    assert "संपूर्ण खरेदीखत" in sale_mr
    assert "45,00,000" in sale_mr


def test_rejects_unapproved_template_variable():
    with pytest.raises(TemplateValidationError, match="Unapproved template variable"):
        validate_template_fields(
            "rental_agreement_mp",
            {
                "landlord_name": "Rajesh Sharma",
                "custom_clause": "Tenant must paint the entire building monthly.",
            },
        )


def test_rejects_jinja_syntax_and_html_injection():
    with pytest.raises(TemplateValidationError, match="disallowed template or HTML"):
        validate_template_fields(
            "rental_agreement_mp",
            {"landlord_name": "{{ 7 * 7 }}"},
        )

    with pytest.raises(TemplateValidationError, match="disallowed template or HTML"):
        validate_template_fields(
            "sale_deed_mp",
            {"seller_name": "<script>alert(1)</script>"},
        )


def test_rejects_custom_legal_clause_smuggling():
    with pytest.raises(TemplateValidationError, match="custom legal clause"):
        validate_template_fields(
            "rental_agreement_mp",
            {
                "property_description": (
                    "2 BHK flat. Clause 12: Tenant shall indemnify and hold harmless the landlord."
                )
            },
        )


def test_indian_currency_formatting_and_words():
    assert format_inr(15000) == "15,000"
    assert format_inr(4500000) == "45,00,000"
    assert inr_to_words(15000) == "Rupees Fifteen Thousand Only"
    assert inr_to_words(4500000) == "Rupees Forty Five Lakh Only"
