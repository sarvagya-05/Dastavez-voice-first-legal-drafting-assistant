"""Tests for multilingual structured entity extraction and voice corrections."""

from backend.config import Settings
from backend.extractor import apply_voice_correction, extract_entities


def _offline_settings() -> Settings:
    return Settings(
        app_name="Dastavez",
        port=3000,
        stt_engine="local",
        whisper_model_size="medium",
        whisper_device="cpu",
        whisper_compute_type="int8",
        openai_api_key=None,
        openai_whisper_model="whisper-1",
        extraction_model="gpt-4o-mini",
        max_audio_bytes=25 * 1024 * 1024,
    )


def test_extract_rental_english():
    transcript = (
        "Execution place Bhopal, date 01/12/2026. Landlord Rajesh Sharma, "
        "tenant Priya Verma, property address Flat 203 Kolar Road Bhopal, "
        "monthly rent 15000, security deposit 30000, starting from 01/12/2026."
    )
    fields, extracted, missing, method, _ = extract_entities(
        document_type="rental_agreement_mp",
        language="en",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert method == "deterministic_multilingual"
    assert fields["landlord_name"] == "Rajesh Sharma"
    assert fields["tenant_name"] == "Priya Verma"
    assert fields["monthly_rent_inr"] == 15000.0
    assert fields["security_deposit_inr"] == 30000.0
    assert fields["lease_end_date"] == "01/11/2027"
    assert "Bhopal" in fields["execution_place"]
    assert missing == []
    assert "monthly_rent_inr" in extracted


def test_extract_rental_hindi_colloquial():
    transcript = (
        "दिनांक 01/12/2026 स्थान भोपाल। मकान मालिक राजेश शर्मा, किरायेदार प्रिया वर्मा। "
        "मकान का पता फ्लैट 203 कोलार रोड भोपाल। मासिक किराया 15000 रुपये, अमानत 30000 रुपये, "
        "प्रारंभ 01/12/2026।"
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="rental_agreement_mp",
        language="hi",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["landlord_name"] == "राजेश शर्मा"
    assert fields["tenant_name"] == "प्रिया वर्मा"
    assert fields["monthly_rent_inr"] == 15000.0
    assert fields["security_deposit_inr"] == 30000.0
    assert missing == []


def test_extract_sale_deed_marathi_and_colloquial():
    transcript = (
        "तारीख 30/11/2026 इंदौर. विक्रेता महेश तिवारी, खरेदीदार सुनीता देशमुख. "
        "मालमत्ता प्लॉट 74 महालक्ष्मी नगर इंदौर, खसरा क्रमांक 142/2, क्षेत्रफळ 1500 sq ft, "
        "विक्री किंमत 45 लाख, बयाणा 5 लाख."
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="sale_deed_mp",
        language="mr",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["seller_name"] == "महेश तिवारी"
    assert fields["buyer_name"] == "सुनीता देशमुख"
    assert fields["khasra_or_plot_number"] == "142/2"
    assert fields["area_sqft"] == 1500.0
    assert fields["sale_consideration_inr"] == 4500000.0
    assert fields["advance_paid_inr"] == 500000.0
    assert fields["balance_paid_inr"] == 4000000.0
    assert missing == []


def test_extract_conversational_hindi_sov_and_indic_dates():
    transcript = (
        "राजेश शर्मा मकान मालिक हैं और प्रिया वर्मा किरायेदार हैं। "
        "पता फ्लैट 203 कोलार रोड भोपाल है। किराया 15000 रुपये प्रति माह है "
        "और जमानत 30000 रुपये है। यह 1 दिसंबर 2026 से शुरू होगा।"
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="rental_agreement_mp",
        language="hi",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["landlord_name"] == "राजेश शर्मा"
    assert fields["tenant_name"] == "प्रिया वर्मा"
    assert fields["property_address"] == "फ्लैट 203 कोलार रोड भोपाल है" or "फ्लैट 203 कोलार रोड भोपाल" in fields["property_address"]
    assert fields["monthly_rent_inr"] == 15000.0
    assert fields["security_deposit_inr"] == 30000.0
    assert fields["lease_start_date"] == "1 December 2026"
    assert fields["lease_end_date"] == "01/11/2027"
    assert missing == []


def test_extract_conversational_hindi_sale_deed_age_and_area():
    transcript = (
        "विक्रेता का नाम महेश तिवारी, उम्र 54 साल, क्रेता सुनीता देशमुख, उम्र 39 साल, "
        "संपत्ति प्लॉट 74 महालक्ष्मी नगर इंदौर, खसरा नंबर 142/2, रकबा 1500 स्क्वेयर फीट, "
        "विक्रय मूल्य 45 लाख, बयाना 5 लाख।"
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="sale_deed_mp",
        language="hi",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["seller_name"] == "महेश तिवारी"
    assert fields["seller_age"] == 54
    assert fields["buyer_name"] == "सुनीता देशमुख"
    assert fields["buyer_age"] == 39
    assert fields["khasra_or_plot_number"] == "142/2"
    assert fields["area_sqft"] == 1500.0
    assert fields["sale_consideration_inr"] == 4500000.0
    assert fields["advance_paid_inr"] == 500000.0
    assert missing == []


def test_voice_correction_updates_only_target_field():
    current = {
        "landlord_name": "Rajesh Sharma",
        "tenant_name": "Priya Verma",
        "monthly_rent_inr": 15000,
    }
    updated, updated_keys, _ = apply_voice_correction(
        document_type="rental_agreement_mp",
        language="en",
        correction_text="Change monthly rent to 18000",
        current_fields=current,
        settings=_offline_settings(),
    )
    assert updated["monthly_rent_inr"] == 18000.0
    assert updated["landlord_name"] == "Rajesh Sharma"
    assert updated_keys == ["monthly_rent_inr"]


def test_extract_spoken_numbers_and_conversational_colloquial():
    transcript = (
        "Makan malik ka naam Rajesh Sharma hai, kirayedar ka naam Priya Verma hai. "
        "Property address Flat 203 Kolar Road Bhopal. "
        "Monthly bhaada fifteen thousand rupees, amanat thirty thousand rupees, "
        "starting from 1st December 2026."
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="rental_agreement_mp",
        language="hi",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["landlord_name"] == "Rajesh Sharma"
    assert fields["tenant_name"] == "Priya Verma"
    assert fields["monthly_rent_inr"] == 15000.0
    assert fields["security_deposit_inr"] == 30000.0
    assert fields["lease_start_date"] == "1 December 2026"
    assert fields["lease_end_date"] == "01/11/2027"
    assert missing == []


def test_extract_sale_deed_mulya_and_slash_khasra():
    transcript = (
        "Vikreta ka naam Mahesh Tiwari hai, kreta Sunita Deshmukh hai. "
        "Property Plot 74 Mahalaxmi Nagar Indore, khasra 142 slash 2, "
        "rakba 1500 sq ft, vikray mulya forty five lakh, bayana five lakh."
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="sale_deed_mp",
        language="en",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["seller_name"] == "Mahesh Tiwari"
    assert fields["buyer_name"] == "Sunita Deshmukh"
    assert fields["khasra_or_plot_number"] == "142/2"
    assert fields["sale_consideration_inr"] == 4500000.0
    assert fields["advance_paid_inr"] == 500000.0
    assert fields["balance_paid_inr"] == 4000000.0
    assert missing == []


def test_extract_conversational_hindi_sov_and_indic_dates():
    transcript = (
        "राजेश शर्मा मकान मालिक हैं और प्रिया वर्मा किरायेदार हैं। "
        "पता फ्लैट 203 कोलार रोड भोपाल है। किराया 15000 रुपये प्रति माह है "
        "और जमानत 30000 रुपये है। यह 1 दिसंबर 2026 से शुरू होगा।"
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="rental_agreement_mp",
        language="hi",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["landlord_name"] == "राजेश शर्मा"
    assert fields["tenant_name"] == "प्रिया वर्मा"
    assert fields["property_address"] == "फ्लैट 203 कोलार रोड भोपाल है" or "फ्लैट 203 कोलार रोड भोपाल" in fields["property_address"]
    assert fields["monthly_rent_inr"] == 15000.0
    assert fields["security_deposit_inr"] == 30000.0
    assert fields["lease_start_date"] == "1 December 2026"
    assert fields["lease_end_date"] == "01/11/2027"
    assert missing == []


def test_extract_conversational_hindi_sale_deed_age_and_area():
    transcript = (
        "विक्रेता का नाम महेश तिवारी, उम्र 54 साल, क्रेता सुनीता देशमुख, उम्र 39 साल, "
        "संपत्ति प्लॉट 74 महालक्ष्मी नगर इंदौर, खसरा नंबर 142/2, रकबा 1500 स्क्वेयर फीट, "
        "विक्रय मूल्य 45 लाख, बयाना 5 लाख।"
    )
    fields, _, missing, _, _ = extract_entities(
        document_type="sale_deed_mp",
        language="hi",
        transcript=transcript,
        settings=_offline_settings(),
    )
    assert fields["seller_name"] == "महेश तिवारी"
    assert fields["seller_age"] == 54
    assert fields["buyer_name"] == "सुनीता देशमुख"
    assert fields["buyer_age"] == 39
    assert fields["khasra_or_plot_number"] == "142/2"
    assert fields["area_sqft"] == 1500.0
    assert fields["sale_consideration_inr"] == 4500000.0
    assert fields["advance_paid_inr"] == 500000.0
    assert missing == []
