"""FastAPI backend for Dastavez — Voice-First Legal Document Drafting Assistant."""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import (
    FRONTEND_DIR,
    SUPPORTED_DOCUMENT_TYPES,
    SUPPORTED_LANGUAGES,
    SupportedDocumentType,
    SupportedLanguage,
    get_settings,
)
from backend.extractor import apply_voice_correction, extract_entities
from backend.schemas import (
    DOCUMENT_SCHEMA_MAP,
    CorrectRequest,
    CorrectResponse,
    ExtractRequest,
    ExtractResponse,
    RenderRequest,
    RenderResponse,
    TranscribeResponse,
    VoiceCorrectResponse,
)
from backend.stt_service import transcribe_audio
from backend.template_engine import LegalTemplateEngine
from backend.validator import TemplateValidationError

app = FastAPI(
    title="Dastavez API",
    description="Voice-first Madhya Pradesh legal document drafting assistant.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

template_engine = LegalTemplateEngine()

_SAMPLE_DICTATIONS: dict[str, dict[str, str]] = {
    "rental_agreement_mp": {
        "en": (
            "Execution place Bhopal, date 01/12/2026. Landlord Rajesh Sharma, "
            "landlord address E-4/45 Arera Colony Bhopal. Tenant Priya Verma, "
            "tenant address 12 Civil Lines Jabalpur. Property description 2 BHK residential flat, "
            "property address Flat 203 Silver Oak Residency Kolar Road Bhopal. "
            "Monthly rent 15000, security deposit 30000, starting from 01/12/2026, "
            "due on 5th, 1 month notice. Witness 1 Amit Joshi, witness 2 Neha Kulkarni."
        ),
        "hi": (
            "दिनांक 01/12/2026 स्थान भोपाल। मकान मालिक राजेश शर्मा, "
            "किरायेदार प्रिया वर्मा। मकान का पता फ्लैट 203 सिल्वर ओक कोलार रोड भोपाल। "
            "मासिक किराया 15000 रुपये, अमानत 30000 रुपये, प्रारंभ 01/12/2026। "
            "गवाह 1 अमित जोशी, गवाह 2 नेहा कुलकर्णी।"
        ),
        "mr": (
            "तारीख 01/12/2026 इंदौर. घरमालक राजेश शर्मा, भाडेकरू प्रिया वर्मा. "
            "जागेचा पत्ता फ्लॅट 203 विजय नगर इंदौर. भाडे 15000 रुपये, अनामत 30000 रुपये, "
            "पासून 01/12/2026."
        ),
    },
    "sale_deed_mp": {
        "en": (
            "Execution place Indore, date 30/11/2026. Seller Mahesh Tiwari, seller age 54, "
            "seller address 18 Scheme No 54 Vijay Nagar Indore. Buyer Sunita Deshmukh, buyer age 39, "
            "buyer address 42 Saket Nagar Indore. Property situated at Plot 74 Mahalaxmi Nagar Indore, "
            "Khasra number 142/2, area 1500 sq ft, Tehsil Indore, District Indore. "
            "North 30 ft Road, South Plot 75, East Plot 73, West Open Park. "
            "Sale consideration 45 lakh, advance paid 5 lakh, RTGS Ref HDFC998123, "
            "stamp duty 337500, registration fee 45000."
        ),
        "hi": (
            "दिनांक 30/11/2026 इंदौर। विक्रेता महेश तिवारी, क्रेता सुनीता देशमुख। "
            "संपत्ति प्लॉट 74 महालक्ष्मी नगर इंदौर, खसरा नंबर 142/2, रकबा 1500 वर्ग फुट, "
            "तहसील इंदौर जिला इंदौर। विक्रय मूल्य 45 लाख, बयाना 5 लाख, "
            "स्टाम्प ड्यूटी 337500, पंजीयन शुल्क 45000।"
        ),
        "mr": (
            "तारीख 30/11/2026 इंदौर. विक्रेता महेश तिवारी, खरेदीदार सुनीता देशमुख. "
            "मालमत्ता प्लॉट 74 महालक्ष्मी नगर इंदौर, खसरा क्रमांक 142/2, क्षेत्रफळ 1500 sq ft, "
            "तहसील इंदौर जिल्हा इंदौर. विक्री किंमत 45 लाख, बयाणा 5 लाख."
        ),
    },
}


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    """Return service status, configuration flags, and supported document schemas."""
    settings = get_settings()
    schemas_meta: dict[str, list[dict[str, Any]]] = {}
    for doc_id, model_cls in DOCUMENT_SCHEMA_MAP.items():
        schemas_meta[doc_id] = [
            {
                "name": field_name,
                "description": info.description or field_name,
                "default": info.default,
                "type": "number" if "int" in str(info.annotation) or "float" in str(info.annotation) else "text",
            }
            for field_name, info in model_cls.model_fields.items()
        ]

    return {
        "status": "ok",
        "app": settings.app_name,
        "stt_provider": settings.active_stt_provider,
        "stt_engine": settings.stt_engine,
        "local_whisper_ready": True,
        "whisper_model_size": settings.whisper_model_size,
        "whisper_device": settings.whisper_device,
        "whisper_compute_type": settings.whisper_compute_type,
        "openai_key_configured": settings.has_openai_key,
        "openai_whisper_model": settings.openai_whisper_model,
        "supported_languages": list(SUPPORTED_LANGUAGES.values()),
        "supported_documents": list(SUPPORTED_DOCUMENT_TYPES.values()),
        "schemas": schemas_meta,
    }


@app.get("/api/samples")
def get_sample_dictations() -> dict[str, dict[str, str]]:
    """Return built-in multilingual sample dictations for quick offline testing."""
    return _SAMPLE_DICTATIONS


@app.post("/api/transcribe", response_model=TranscribeResponse)
async def transcribe_endpoint(
    file: UploadFile = File(...),
    language: SupportedLanguage = Form("en"),
) -> TranscribeResponse:
    """Transcribe uploaded voice audio in English, Hindi, or Marathi via Whisper."""
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=422, detail=f"Unsupported language: {language}")

    settings = get_settings()
    audio_bytes = await file.read()
    return transcribe_audio(
        audio_bytes=audio_bytes,
        filename=file.filename or "dictation.webm",
        language=language,
        settings=settings,
    )


@app.post("/api/extract", response_model=ExtractResponse)
def extract_endpoint(payload: ExtractRequest) -> ExtractResponse:
    """Extract strictly validated template variables from a transcript."""
    settings = get_settings()
    try:
        fields, extracted_keys, missing_rec, method, warnings = extract_entities(
            document_type=payload.document_type,
            language=payload.language,
            transcript=payload.transcript,
            settings=settings,
        )
    except TemplateValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return ExtractResponse(
        document_type=payload.document_type,
        language=payload.language,
        fields=fields,
        extracted_keys=extracted_keys,
        missing_recommended=missing_rec,
        extraction_method=method,
        warnings=warnings,
    )


@app.post("/api/correct", response_model=CorrectResponse)
def correct_endpoint(payload: CorrectRequest) -> CorrectResponse:
    """Apply a natural voice/text correction to specific extracted fields."""
    settings = get_settings()
    try:
        updated_fields, updated_keys, message = apply_voice_correction(
            document_type=payload.document_type,
            language=payload.language,
            correction_text=payload.correction_text,
            current_fields=payload.current_fields,
            settings=settings,
        )
    except TemplateValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return CorrectResponse(
        document_type=payload.document_type,
        fields=updated_fields,
        updated_keys=updated_keys,
        message=message,
    )


@app.post("/api/correct-voice", response_model=VoiceCorrectResponse)
async def correct_voice_endpoint(
    file: UploadFile = File(...),
    document_type: SupportedDocumentType = Form(...),
    language: SupportedLanguage = Form("en"),
    current_fields_json: str = Form("{}"),
) -> VoiceCorrectResponse:
    """Transcribe a short voice correction clip and update targeted fields directly."""
    try:
        current_fields = json.loads(current_fields_json or "{}")
        if not isinstance(current_fields, dict):
            raise ValueError("current_fields_json must decode to a JSON object.")
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid current_fields_json: {exc}") from exc

    settings = get_settings()
    audio_bytes = await file.read()
    stt_result = transcribe_audio(
        audio_bytes=audio_bytes,
        filename=file.filename or "correction.webm",
        language=language,
        settings=settings,
    )
    if stt_result.status != "ok" or not stt_result.transcript:
        return VoiceCorrectResponse(
            status="error",
            document_type=document_type,
            transcript=stt_result.transcript,
            fields=current_fields,
            updated_keys=[],
            message=(
                stt_result.message
                if stt_result.status != "ok"
                else "No speech detected in correction recording. Please try speaking again."
            ),
        )

    try:
        updated_fields, updated_keys, message = apply_voice_correction(
            document_type=document_type,
            language=language,
            correction_text=stt_result.transcript,
            current_fields=current_fields,
            settings=settings,
        )
    except TemplateValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return VoiceCorrectResponse(
        status="ok",
        document_type=document_type,
        transcript=stt_result.transcript,
        fields=updated_fields,
        updated_keys=updated_keys,
        message=message,
    )


@app.post("/api/render", response_model=RenderResponse)
def render_endpoint(payload: RenderRequest) -> RenderResponse:
    """Validate template variables and render the pre-approved MP legal document."""
    try:
        html, validated_fields, missing_rec = template_engine.render(
            payload.document_type,
            payload.fields,
            output_language=payload.output_language,
            strict_required=payload.strict_required,
        )
    except TemplateValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return RenderResponse(
        document_type=payload.document_type,
        output_language=payload.output_language,
        html=html,
        validated_fields=validated_fields,
        missing_recommended=missing_rec,
    )


if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    """Serve the minimalist Dastavez web interface."""
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.is_file():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(index_path))


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run("backend.main:app", host="0.0.0.0", port=settings.port, reload=False)
