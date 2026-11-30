"""Strict Pydantic schemas for Madhya Pradesh legal document templates.

Every model sets ``extra="forbid"`` so arbitrary keys, custom clauses, or
unapproved fields are rejected at validation time.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.config import SupportedDocumentType, SupportedLanguage


class StrictSchema(BaseModel):
    """Base schema forbidding any undeclared fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RentalAgreementMPFields(StrictSchema):
    """Designated template variables for an MP 11-Month Residential Rental Agreement."""

    execution_date: str = Field(default="", max_length=40, description="Date of agreement execution (DD/MM/YYYY)")
    execution_place: str = Field(
        default="Bhopal, Madhya Pradesh",
        max_length=120,
        description="City/Town of execution in Madhya Pradesh",
    )
    landlord_name: str = Field(default="", max_length=120, description="Full name of Landlord (Makan Malik)")
    landlord_father_or_spouse: str = Field(
        default="", max_length=120, description="Father's or Spouse's name of Landlord"
    )
    landlord_address: str = Field(default="", max_length=300, description="Permanent address of Landlord")
    landlord_id_number: str = Field(
        default="", max_length=40, description="Masked Aadhaar/PAN reference of Landlord"
    )
    tenant_name: str = Field(default="", max_length=120, description="Full name of Tenant (Kirayedar)")
    tenant_father_or_spouse: str = Field(
        default="", max_length=120, description="Father's or Spouse's name of Tenant"
    )
    tenant_address: str = Field(default="", max_length=300, description="Permanent address of Tenant")
    tenant_id_number: str = Field(
        default="", max_length=40, description="Masked Aadhaar/PAN reference of Tenant"
    )
    property_address: str = Field(
        default="", max_length=300, description="Full address of the rented premises in MP"
    )
    property_description: str = Field(
        default="Residential Premises",
        max_length=200,
        description="Type and floor/room details of rented premises",
    )
    monthly_rent_inr: float | None = Field(
        default=None, ge=0, le=10_000_000, description="Monthly rent (Kiraya/Bhaada) in INR"
    )
    security_deposit_inr: float | None = Field(
        default=None, ge=0, le=100_000_000, description="Refundable security deposit (Amanat) in INR"
    )
    lease_start_date: str = Field(default="", max_length=40, description="11-month lease start date")
    lease_end_date: str = Field(default="", max_length=40, description="11-month lease end date")
    rent_due_day: int = Field(default=5, ge=1, le=28, description="Day of each month rent is due")
    notice_period_months: int = Field(default=1, ge=1, le=6, description="Termination notice period in months")
    stamp_duty_e_stamp_no: str = Field(
        default="", max_length=60, description="MP e-Stamp / Stamp Paper serial number"
    )
    witness_1_name: str = Field(default="", max_length=120, description="Name of Witness 1")
    witness_2_name: str = Field(default="", max_length=120, description="Name of Witness 2")


class SaleDeedMPFields(StrictSchema):
    """Designated template variables for an MP Property Registry Sale Deed (Vikray Patra)."""

    execution_date: str = Field(default="", max_length=40, description="Date of execution (DD/MM/YYYY)")
    execution_place: str = Field(
        default="Indore, Madhya Pradesh",
        max_length=120,
        description="Sub-Registrar Office / City in Madhya Pradesh",
    )
    seller_name: str = Field(default="", max_length=120, description="Full name of Seller (Vikreta)")
    seller_father_or_spouse: str = Field(
        default="", max_length=120, description="Father's or Spouse's name of Seller"
    )
    seller_age: int | None = Field(default=None, ge=18, le=120, description="Age of Seller in years")
    seller_address: str = Field(default="", max_length=300, description="Residential address of Seller")
    seller_pan_or_id: str = Field(default="", max_length=40, description="PAN or masked Aadhaar of Seller")
    buyer_name: str = Field(default="", max_length=120, description="Full name of Buyer (Kreta)")
    buyer_father_or_spouse: str = Field(
        default="", max_length=120, description="Father's or Spouse's name of Buyer"
    )
    buyer_age: int | None = Field(default=None, ge=18, le=120, description="Age of Buyer in years")
    buyer_address: str = Field(default="", max_length=300, description="Residential address of Buyer")
    buyer_pan_or_id: str = Field(default="", max_length=40, description="PAN or masked Aadhaar of Buyer")
    property_description: str = Field(
        default="", max_length=350, description="Property schedule (House/Plot, Ward, Colony, City)"
    )
    khasra_or_plot_number: str = Field(
        default="", max_length=80, description="Khasra / Survey / Plot Number"
    )
    area_sqft: float | None = Field(
        default=None, gt=0, le=10_000_000, description="Area (Rakba) in square feet"
    )
    tehsil_and_district: str = Field(
        default="", max_length=150, description="Tehsil and District in Madhya Pradesh"
    )
    boundary_north: str = Field(default="", max_length=120, description="North boundary (Uttar)")
    boundary_south: str = Field(default="", max_length=120, description="South boundary (Dakshin)")
    boundary_east: str = Field(default="", max_length=120, description="East boundary (Purv)")
    boundary_west: str = Field(default="", max_length=120, description="West boundary (Pashchim)")
    sale_consideration_inr: float | None = Field(
        default=None, ge=0, le=10_000_000_000, description="Total Sale Consideration (Vikray Mulya) in INR"
    )
    advance_paid_inr: float | None = Field(
        default=None, ge=0, le=10_000_000_000, description="Advance / Earnest money (Bayana) in INR"
    )
    balance_paid_inr: float | None = Field(
        default=None, ge=0, le=10_000_000_000, description="Balance amount paid at registration in INR"
    )
    payment_mode_details: str = Field(
        default="", max_length=200, description="RTGS/NEFT/Cheque/DD payment reference details"
    )
    stamp_duty_inr: float | None = Field(
        default=None, ge=0, le=1_000_000_000, description="MP Sampada e-Stamp duty paid in INR"
    )
    registration_fee_inr: float | None = Field(
        default=None, ge=0, le=100_000_000, description="Registration fee paid in INR"
    )
    witness_1_name: str = Field(default="", max_length=120, description="Name of Witness 1")
    witness_2_name: str = Field(default="", max_length=120, description="Name of Witness 2")


DOCUMENT_SCHEMA_MAP: dict[str, type[StrictSchema]] = {
    "rental_agreement_mp": RentalAgreementMPFields,
    "sale_deed_mp": SaleDeedMPFields,
}

REQUIRED_FOR_FINAL_PRINT: dict[str, list[str]] = {
    "rental_agreement_mp": [
        "landlord_name",
        "tenant_name",
        "property_address",
        "monthly_rent_inr",
        "lease_start_date",
    ],
    "sale_deed_mp": [
        "seller_name",
        "buyer_name",
        "property_description",
        "khasra_or_plot_number",
        "sale_consideration_inr",
    ],
}


class ExtractRequest(StrictSchema):
    """Request payload for extracting structured fields from transcribed text."""

    document_type: SupportedDocumentType
    language: SupportedLanguage = "en"
    transcript: str = Field(..., min_length=1, max_length=8000)


class CorrectRequest(StrictSchema):
    """Request payload for applying a voice or text correction to existing fields."""

    document_type: SupportedDocumentType
    language: SupportedLanguage = "en"
    correction_text: str = Field(..., min_length=1, max_length=2000)
    current_fields: dict[str, Any] = Field(default_factory=dict)


class RenderRequest(StrictSchema):
    """Request payload for validating fields and rendering the legal document."""

    document_type: SupportedDocumentType
    output_language: SupportedLanguage = Field(
        default="en",
        description="Target language for rendered legal document ('en', 'hi', or 'mr').",
    )
    fields: dict[str, Any]
    strict_required: bool = Field(
        default=False,
        description="If true, require all core mandatory fields to be non-empty before rendering.",
    )


class TranscribeResponse(BaseModel):
    """Response payload for speech-to-text transcription."""

    status: Literal["ok", "error"]
    language: SupportedLanguage
    transcript: str = ""
    message: str = ""
    provider: str = "faster-whisper-local"


class ExtractResponse(BaseModel):
    """Response payload for structured entity extraction."""

    document_type: SupportedDocumentType
    language: SupportedLanguage
    fields: dict[str, Any]
    extracted_keys: list[str]
    missing_recommended: list[str]
    extraction_method: str
    warnings: list[str] = Field(default_factory=list)


class CorrectResponse(BaseModel):
    """Response payload for targeted field correction."""

    document_type: SupportedDocumentType
    fields: dict[str, Any]
    updated_keys: list[str]
    message: str


class VoiceCorrectResponse(BaseModel):
    """Response payload for direct audio-to-field voice correction."""

    status: Literal["ok", "error"]
    document_type: SupportedDocumentType
    transcript: str = ""
    fields: dict[str, Any]
    updated_keys: list[str]
    message: str


class RenderResponse(BaseModel):
    """Response payload containing validated fields and rendered HTML."""

    document_type: SupportedDocumentType
    output_language: SupportedLanguage = "en"
    html: str
    validated_fields: dict[str, Any]
    missing_recommended: list[str]
