"""End-to-end FastAPI endpoint tests."""

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_external_openai_calls(monkeypatch):
    """Ensure API tests run offline deterministically without external API calls."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def test_health_endpoint_boots_without_keys():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["stt_provider"] == "faster-whisper-local"
    assert data["local_whisper_ready"] is True
    assert data["whisper_device"] == "cpu"
    assert data["whisper_compute_type"] == "int8"
    assert len(data["supported_languages"]) == 3
    assert len(data["supported_documents"]) == 2


def test_transcribe_local_whisper_works_without_keys(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    captured_calls = {}

    class _FakeSegment:
        def __init__(self, text: str) -> None:
            self.text = text

    class _FakeModel:
        def transcribe(self, audio_path, **kwargs):
            captured_calls["audio_path"] = audio_path
            captured_calls["kwargs"] = kwargs
            return [_FakeSegment("किरायेदार प्रिया वर्मा,"), _FakeSegment("मासिक किराया 15000 रुपये")], None

    monkeypatch.setattr("backend.stt_service.get_whisper_model", lambda _settings: _FakeModel())

    resp = client.post(
        "/api/transcribe",
        data={"language": "hi"},
        files={"file": ("clip.webm", b"fake-webm-bytes", "audio/webm")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["provider"] == "faster-whisper-local"
    assert data["transcript"] == "किरायेदार प्रिया वर्मा, मासिक किराया 15000 रुपये"
    assert captured_calls["kwargs"]["language"] == "hi"
    assert "किरायेदार" in captured_calls["kwargs"]["initial_prompt"]
    assert captured_calls["kwargs"]["vad_filter"] is True


def test_extract_and_render_flow():
    extract_resp = client.post(
        "/api/extract",
        json={
            "document_type": "sale_deed_mp",
            "language": "en",
            "transcript": (
                "Seller Mahesh Tiwari, buyer Sunita Deshmukh, property Plot 74 Indore, "
                "Khasra 142/2, area 1500 sq ft, sale consideration 45 lakh, advance 5 lakh."
            ),
        },
    )
    assert extract_resp.status_code == 200
    fields = extract_resp.json()["fields"]
    assert fields["sale_consideration_inr"] == 4500000.0

    render_resp = client.post(
        "/api/render",
        json={"document_type": "sale_deed_mp", "fields": fields, "strict_required": True},
    )
    assert render_resp.status_code == 200
    html = render_resp.json()["html"]
    assert "Mahesh Tiwari" in html
    assert "45,00,000" in html


def test_render_rejects_unapproved_field():
    resp = client.post(
        "/api/render",
        json={
            "document_type": "rental_agreement_mp",
            "fields": {"landlord_name": "Rajesh", "invented_clause": "Free house"},
        },
    )
    assert resp.status_code == 422
    assert "Unapproved template variable" in resp.json()["detail"]


def test_frontend_serves_at_root():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Dastavez" in resp.text


def test_transcribe_empty_audio_fails_gracefully():
    resp = client.post(
        "/api/transcribe",
        data={"language": "en"},
        files={"file": ("empty.webm", b"", "audio/webm")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "error"
    assert "empty" in data["message"].lower()


def test_extract_rejects_empty_transcript_and_invalid_language():
    empty_resp = client.post(
        "/api/extract",
        json={"document_type": "rental_agreement_mp", "language": "en", "transcript": "   "},
    )
    assert empty_resp.status_code == 422

    bad_lang_resp = client.post(
        "/api/extract",
        json={"document_type": "rental_agreement_mp", "language": "fr", "transcript": "Rent 10000"},
    )
    assert bad_lang_resp.status_code == 422


def test_render_strict_required_rejects_incomplete_fields():
    resp = client.post(
        "/api/render",
        json={
            "document_type": "rental_agreement_mp",
            "fields": {"landlord_name": "Rajesh Sharma"},
            "strict_required": True,
        },
    )
    assert resp.status_code == 422
    assert "Missing required fields" in resp.json()["detail"]


def test_render_supports_independent_output_languages():
    for lang, expected_phrase in (
        ("en", "RENTAL AGREEMENT (11 MONTHS)"),
        ("hi", "किरायानामा"),
        ("mr", "भाडेकरार"),
    ):
        resp = client.post(
            "/api/render",
            json={
                "document_type": "rental_agreement_mp",
                "output_language": lang,
                "fields": {"landlord_name": "Rajesh Sharma", "monthly_rent_inr": 15000},
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["output_language"] == lang
        assert expected_phrase in body["html"]
        assert "Rajesh Sharma" in body["html"]


def test_transcribe_vad_fallback_and_direct_voice_correction(monkeypatch):
    import json

    class _FakeSegment:
        def __init__(self, text: str) -> None:
            self.text = text

    class _FallbackModel:
        def transcribe(self, _audio_input, **kwargs):
            # Simulate VAD dropping short voice command on first pass, succeeding on retry
            if kwargs.get("vad_filter", True):
                return [], None
            return [_FakeSegment("Change monthly rent to 22000")], None

    monkeypatch.setattr("backend.stt_service.get_whisper_model", lambda _s: _FallbackModel())

    resp = client.post(
        "/api/correct-voice",
        data={
            "document_type": "rental_agreement_mp",
            "language": "en",
            "current_fields_json": json.dumps(
                {"landlord_name": "Rajesh Sharma", "monthly_rent_inr": 15000}
            ),
        },
        files={"file": ("correction.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["transcript"] == "Change monthly rent to 22000"
    assert body["updated_keys"] == ["monthly_rent_inr"]
    assert body["fields"]["monthly_rent_inr"] == 22000.0
    assert body["fields"]["landlord_name"] == "Rajesh Sharma"


def test_hybrid_stt_falls_back_to_local_when_openai_fails(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-placeholder-12345")

    def _boom(**_kwargs):
        raise RuntimeError("Simulated OpenAI outage")

    class _Seg:
        def __init__(self, text: str) -> None:
            self.text = text

    class _LocalFallbackModel:
        def transcribe(self, _audio_input, **_kwargs):
            return [_Seg("मकान मालिक राजेश शर्मा")], None

    monkeypatch.setattr("backend.stt_service._transcribe_with_openai", _boom)
    monkeypatch.setattr("backend.stt_service.get_whisper_model", lambda _s: _LocalFallbackModel())

    resp = client.post(
        "/api/transcribe",
        data={"language": "hi"},
        files={"file": ("clip.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["provider"] == "faster-whisper-local"
    assert body["transcript"] == "मकान मालिक राजेश शर्मा"
