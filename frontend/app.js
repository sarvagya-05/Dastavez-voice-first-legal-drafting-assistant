/* Dastavez Frontend Controller — Local Whisper STT, Direct Voice Corrections, Localized Review & Print */

const state = {
  documentType: "rental_agreement_mp",
  language: "en",
  outputLanguage: "en",
  schemas: {},
  samples: {},
  fields: {},
  missingRecommended: [],
  recentlyUpdatedKeys: new Set(),
  openaiConfigured: false,
  mediaRecorder: null,
  audioChunks: [],
  recordingTarget: null, // "dictation" | "correction"
  recordingMimeType: "audio/webm",
  recordingExtension: "webm",
  playbackObjectUrl: null,
  timerInterval: null,
  elapsedSeconds: 0,
  isTranscribing: false,
};

const LANGUAGE_LABELS = {
  en: "English",
  hi: "Hindi (हिन्दी)",
  mr: "Marathi (मराठी)",
};

const UI_I18N = {
  en: {
    reviewHeading: "Review & Corrections",
    clearFields: "Clear Fields",
    refreshLabel: "Refresh",
    sessionResetMsg: "Fresh session ready — transcript and extracted fields cleared.",
    correctionPlaceholder: "Correction cue, e.g. 'Change monthly rent to 18000'",
    voiceCorrect: "Voice Correct",
    stopVoiceCorrect: "Stop",
    apply: "Apply",
    listeningCorrection: (lang) => `Listening for voice correction (${lang})… Click Stop to apply.`,
    transcribingCorrection: "Transcribing voice correction locally…",
    applyingCorrection: "Applying correction…",
    updatedFieldsMsg: (keys) => `Updated: ${keys.join(", ")}.`,
    noCorrectionMatch: "Could not identify a field to update. Try e.g. 'Change monthly rent to 18000'.",
    missingBanner: (labels) => `Recommended fields still blank: ${labels.join(", ")}`,
    previewTitle: "Print-Ready Legal Preview",
    previewFormat: "A4 · MP Registrar Format",
    outputBadge: (lang) => `Output: ${lang}`,
    presets: {
      rental_agreement_mp: [
        "Change monthly rent to 18000",
        "Update security deposit to 36000",
        "Set witness 1 to Suresh Patel",
      ],
      sale_deed_mp: [
        "Change sale consideration to 50 lakh",
        "Update advance to 8 lakh",
        "Set witness 1 to Ramesh Joshi",
      ],
    },
  },
  hi: {
    reviewHeading: "समीक्षा एवं सुधार",
    clearFields: "फ़ील्ड साफ़ करें",
    refreshLabel: "रीफ़्रेश",
    sessionResetMsg: "नया सत्र तैयार — पिछला ट्रांसक्रिप्ट और फ़ील्ड साफ़ कर दिए गए हैं।",
    correctionPlaceholder: "सुधार निर्देश, जैसे 'किराया बदलकर 18000 करें'",
    voiceCorrect: "बोलकर सुधारें",
    stopVoiceCorrect: "रोकें",
    apply: "लागू करें",
    listeningCorrection: (lang) => `सुधार सुन रहे हैं (${lang})… लागू करने के लिए रोकें दबाएँ।`,
    transcribingCorrection: "आवाज़ सुधार को स्थानीय रूप से पढ़ा जा रहा है…",
    applyingCorrection: "सुधार लागू किया जा रहा है…",
    updatedFieldsMsg: (keys) => `अपडेट किया गया: ${keys.join(", ")}`,
    noCorrectionMatch: "किस फ़ील्ड को बदलना है यह स्पष्ट नहीं हुआ। जैसे 'किराया बदलकर 18000 करें' बोलें।",
    missingBanner: (labels) => `सुझाए गए फ़ील्ड अभी रिक्त हैं: ${labels.join(", ")}`,
    previewTitle: "प्रिंट-तैयार कानूनी पूर्वावलोकन",
    previewFormat: "A4 · म.प्र. पंजीयक प्रारूप",
    outputBadge: (lang) => `दस्तावेज़ भाषा: ${lang}`,
    presets: {
      rental_agreement_mp: [
        "मासिक किराया 18000 करो",
        "अमानत 36000 करो",
        "गवाह 1 सुरेश पटेल",
      ],
      sale_deed_mp: [
        "विक्रय मूल्य 50 लाख करो",
        "बयाना 8 लाख करो",
        "गवाह 1 रमेश जोशी",
      ],
    },
  },
  mr: {
    reviewHeading: "पडताळणी व दुरुस्ती",
    clearFields: "माहिती पुसा",
    refreshLabel: "रीफ्रेश",
    sessionResetMsg: "नवीन सत्र तयार — मागील उतारा व सर्व रकाने साफ केले आहेत.",
    correctionPlaceholder: "दुरुस्ती सूचना, उदा. 'मासिक भाडे 18000 करा'",
    voiceCorrect: "बोलून दुरुस्त करा",
    stopVoiceCorrect: "थांबा",
    apply: "लागू करा",
    listeningCorrection: (lang) => `दुरुस्ती ऐकत आहोत (${lang})… लागू करण्यासाठी थांबा दाबा.`,
    transcribingCorrection: "आवाज दुरुस्ती स्थानिक पातळीवर तपासली जात आहे…",
    applyingCorrection: "दुरुस्ती लागू केली जात आहे…",
    updatedFieldsMsg: (keys) => `अद्ययावत केले: ${keys.join(", ")}`,
    noCorrectionMatch: "कोणता रकाना बदलायचा ते ओळखता आले नाही. उदा. 'मासिक भाडे 18000 करा' असे बोला.",
    missingBanner: (labels) => `शिफारस केलेले रकाने अद्याप रिकामे आहेत: ${labels.join(", ")}`,
    previewTitle: "प्रिंट-तयार कायदेशीर पूर्वावलोकन",
    previewFormat: "A4 · म.प्र. निबंधक नमुना",
    outputBadge: (lang) => `दस्तऐवज भाषा: ${lang}`,
    presets: {
      rental_agreement_mp: [
        "मासिक भाडे 18000 करा",
        "अनामत 36000 करा",
        "साक्षीदार 1 सुरेश पटेल",
      ],
      sale_deed_mp: [
        "विक्री किंमत 50 लाख करा",
        "बयाणा 8 लाख करा",
        "साक्षीदार 1 रमेश जोशी",
      ],
    },
  },
};

const FIELD_LABELS_I18N = {
  en: {
    execution_date: "Execution Date",
    execution_place: "Execution Place",
    landlord_name: "Landlord Name",
    landlord_father_or_spouse: "Landlord Father / Spouse Name",
    landlord_address: "Landlord Address",
    landlord_id_number: "Landlord ID Reference",
    tenant_name: "Tenant Name",
    tenant_father_or_spouse: "Tenant Father / Spouse Name",
    tenant_address: "Tenant Permanent Address",
    tenant_id_number: "Tenant ID Reference",
    property_address: "Rented Property Address",
    property_description: "Property Description",
    monthly_rent_inr: "Monthly Rent (INR)",
    security_deposit_inr: "Security Deposit (INR)",
    lease_start_date: "Lease Start Date",
    lease_end_date: "Lease End Date",
    rent_due_day: "Rent Due Day (1-28)",
    notice_period_months: "Notice Period (Months)",
    stamp_duty_e_stamp_no: "e-Stamp Serial Number",
    seller_name: "Seller Name (Vikreta)",
    seller_father_or_spouse: "Seller Father / Spouse Name",
    seller_age: "Seller Age",
    seller_address: "Seller Address",
    seller_pan_or_id: "Seller PAN / ID Reference",
    buyer_name: "Buyer Name (Kreta)",
    buyer_father_or_spouse: "Buyer Father / Spouse Name",
    buyer_age: "Buyer Age",
    buyer_address: "Buyer Address",
    buyer_pan_or_id: "Buyer PAN / ID Reference",
    khasra_or_plot_number: "Khasra / Survey / Plot No.",
    area_sqft: "Area / Rakba (Sq. Ft.)",
    tehsil_and_district: "Tehsil & District (MP)",
    boundary_north: "North Boundary",
    boundary_south: "South Boundary",
    boundary_east: "East Boundary",
    boundary_west: "West Boundary",
    sale_consideration_inr: "Sale Consideration (INR)",
    advance_paid_inr: "Advance / Bayana Paid (INR)",
    balance_paid_inr: "Balance Paid (INR)",
    payment_mode_details: "Payment Mode / Ref Details",
    stamp_duty_inr: "Stamp Duty (INR)",
    registration_fee_inr: "Registration Fee (INR)",
    witness_1_name: "Witness 1 Name",
    witness_2_name: "Witness 2 Name",
  },
  hi: {
    execution_date: "निष्पादन दिनांक",
    execution_place: "निष्पादन स्थान",
    landlord_name: "मकान मालिक का नाम",
    landlord_father_or_spouse: "मकान मालिक के पिता / पति का नाम",
    landlord_address: "मकान मालिक का पता",
    landlord_id_number: "मकान मालिक पहचान संदर्भ",
    tenant_name: "किरायेदार का नाम",
    tenant_father_or_spouse: "किरायेदार के पिता / पति का नाम",
    tenant_address: "किरायेदार का स्थायी पता",
    tenant_id_number: "किरायेदार पहचान संदर्भ",
    property_address: "किराये की संपत्ति का पता",
    property_description: "संपत्ति का विवरण",
    monthly_rent_inr: "मासिक किराया (₹)",
    security_deposit_inr: "अमानत / सुरक्षा राशि (₹)",
    lease_start_date: "किराया प्रारंभ दिनांक",
    lease_end_date: "किराया समाप्ति दिनांक",
    rent_due_day: "किराया देय तिथि (1-28)",
    notice_period_months: "नोटिस अवधि (माह)",
    stamp_duty_e_stamp_no: "ई-स्टाम्प क्रमांक",
    seller_name: "विक्रेता का नाम",
    seller_father_or_spouse: "विक्रेता के पिता / पति का नाम",
    seller_age: "विक्रेता की आयु",
    seller_address: "विक्रेता का पता",
    seller_pan_or_id: "विक्रेता पैन / पहचान संदर्भ",
    buyer_name: "क्रेता का नाम",
    buyer_father_or_spouse: "क्रेता के पिता / पति का नाम",
    buyer_age: "क्रेता की आयु",
    buyer_address: "क्रेता का पता",
    buyer_pan_or_id: "क्रेता पैन / पहचान संदर्भ",
    khasra_or_plot_number: "खसरा / सर्वे / प्लॉट क्रमांक",
    area_sqft: "क्षेत्रफल / रकबा (वर्ग फुट)",
    tehsil_and_district: "तहसील एवं जिला (म.प्र.)",
    boundary_north: "उत्तर सीमा",
    boundary_south: "दक्षिण सीमा",
    boundary_east: "पूर्व सीमा",
    boundary_west: "पश्चिम सीमा",
    sale_consideration_inr: "कुल विक्रय मूल्य (₹)",
    advance_paid_inr: "अग्रिम / बयाना राशि (₹)",
    balance_paid_inr: "शेष भुगतान राशि (₹)",
    payment_mode_details: "भुगतान माध्यम / संदर्भ",
    stamp_duty_inr: "स्टाम्प शुल्क (₹)",
    registration_fee_inr: "पंजीयन शुल्क (₹)",
    witness_1_name: "प्रथम साक्षी का नाम",
    witness_2_name: "द्वितीय साक्षी का नाम",
  },
  mr: {
    execution_date: "निष्पादन दिनांक",
    execution_place: "निष्पादन ठिकाण",
    landlord_name: "घरमालकाचे नाव",
    landlord_father_or_spouse: "घरमालकाचे वडील / पतीचे नाव",
    landlord_address: "घरमालकाचा पत्ता",
    landlord_id_number: "घरमालक ओळख संदर्भ",
    tenant_name: "भाडेकरूचे नाव",
    tenant_father_or_spouse: "भाडेकरूचे वडील / पतीचे नाव",
    tenant_address: "भाडेकरूचा कायमचा पत्ता",
    tenant_id_number: "भाडेकरू ओळख संदर्भ",
    property_address: "भाड्याच्या जागेचा पत्ता",
    property_description: "मिळकतीचे वर्णन",
    monthly_rent_inr: "मासिक भाडे (₹)",
    security_deposit_inr: "अनामत रक्कम (₹)",
    lease_start_date: "करार प्रारंभ दिनांक",
    lease_end_date: "करार समाप्ती दिनांक",
    rent_due_day: "भाडे देय तारीख (1-28)",
    notice_period_months: "नोटीस कालावधी (महिने)",
    stamp_duty_e_stamp_no: "ई-स्टॅम्प क्रमांक",
    seller_name: "विक्रेत्याचे नाव",
    seller_father_or_spouse: "विक्रेत्याचे वडील / पतीचे नाव",
    seller_age: "विक्रेत्याचे वय",
    seller_address: "विक्रेत्याचा पत्ता",
    seller_pan_or_id: "विक्रेता पॅन / ओळख संदर्भ",
    buyer_name: "खरेदीदाराचे नाव",
    buyer_father_or_spouse: "खरेदीदाराचे वडील / पतीचे नाव",
    buyer_age: "खरेदीदाराचे वय",
    buyer_address: "खरेदीदाराचा पत्ता",
    buyer_pan_or_id: "खरेदीदार पॅन / ओळख संदर्भ",
    khasra_or_plot_number: "खसरा / सर्व्हे / प्लॉट क्रमांक",
    area_sqft: "क्षेत्रफळ / रकबा (चौ. फूट)",
    tehsil_and_district: "तहसील व जिल्हा (म.प्र.)",
    boundary_north: "उत्तर सीमा",
    boundary_south: "दक्षिण सीमा",
    boundary_east: "पूर्व सीमा",
    boundary_west: "पश्चिम सीमा",
    sale_consideration_inr: "एकूण विक्री किंमत (₹)",
    advance_paid_inr: "आगाऊ / बयाणा रक्कम (₹)",
    balance_paid_inr: "उर्वरित रक्कम (₹)",
    payment_mode_details: "भरणा तपशील / संदर्भ",
    stamp_duty_inr: "मुद्रांक शुल्क (₹)",
    registration_fee_inr: "नोंदणी शुल्क (₹)",
    witness_1_name: "प्रथम साक्षीदाराचे नाव",
    witness_2_name: "द्वितीय साक्षीदाराचे नाव",
  },
};

const WIDE_FIELD_SUFFIXES = ["_address", "_description", "tehsil_and_district", "payment_mode_details"];

const els = {
  apiStatusPill: document.getElementById("apiStatusPill"),
  apiStatusText: document.getElementById("apiStatusText"),
  refreshSessionBtn: document.getElementById("refreshSessionBtn"),
  refreshSessionLabel: document.getElementById("refreshSessionLabel"),
  docTypeSelect: document.getElementById("docTypeSelect"),
  languageSelect: document.getElementById("languageSelect"),
  outputLangSelect: document.getElementById("outputLangSelect"),
  outputLangBadge: document.getElementById("outputLangBadge"),
  previewTitle: document.getElementById("previewTitle"),
  previewFormatBadge: document.getElementById("previewFormatBadge"),
  audioFileInput: document.getElementById("audioFileInput"),
  loadSampleBtn: document.getElementById("loadSampleBtn"),
  sttSpinner: document.getElementById("sttSpinner"),
  recordBtn: document.getElementById("recordBtn"),
  recordBtnLabel: document.getElementById("recordBtnLabel"),
  recordTimer: document.getElementById("recordTimer"),
  recordingIndicator: document.getElementById("recordingIndicator"),
  recordingStatusText: document.getElementById("recordingStatusText"),
  audioPlayback: document.getElementById("audioPlayback"),
  sttBanner: document.getElementById("sttBanner"),
  transcriptBox: document.getElementById("transcriptBox"),
  extractBtn: document.getElementById("extractBtn"),
  extractMeta: document.getElementById("extractMeta"),
  reviewHeading: document.getElementById("reviewHeading"),
  correctionInput: document.getElementById("correctionInput"),
  correctionSpinner: document.getElementById("correctionSpinner"),
  correctMicBtn: document.getElementById("correctMicBtn"),
  correctMicLabel: document.getElementById("correctMicLabel"),
  correctionRecordingIndicator: document.getElementById("correctionRecordingIndicator"),
  correctionRecordingText: document.getElementById("correctionRecordingText"),
  applyCorrectionBtn: document.getElementById("applyCorrectionBtn"),
  correctionPresets: document.getElementById("correctionPresets"),
  correctionStatus: document.getElementById("correctionStatus"),
  missingBanner: document.getElementById("missingBanner"),
  fieldsForm: document.getElementById("fieldsForm"),
  resetFieldsBtn: document.getElementById("resetFieldsBtn"),
  documentPreview: document.getElementById("documentPreview"),
  renderErrorBadge: document.getElementById("renderErrorBadge"),
  printBtn: document.getElementById("printBtn"),
};

function getUI() {
  return UI_I18N[state.outputLanguage] || UI_I18N.en;
}

function formatFieldLabel(name) {
  const dict = FIELD_LABELS_I18N[state.outputLanguage] || FIELD_LABELS_I18N.en;
  if (dict[name]) return dict[name];
  return name
    .replace(/_inr$/, " (INR)")
    .replace(/_sqft$/, " (Sq. Ft.)")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function isWideField(name) {
  return WIDE_FIELD_SUFFIXES.some((s) => name.endsWith(s) || name === s);
}

/**
 * Show a status banner with semantic tone: "info" | "ok" | "warn" | "error".
 */
function showBanner(el, message, tone = "info") {
  el.classList.remove("banner-ok", "banner-warn", "banner-error");
  if (!message) {
    el.classList.add("hidden");
    el.textContent = "";
    return;
  }
  el.textContent = message;
  el.classList.remove("hidden");
  if (tone === "ok") el.classList.add("banner-ok");
  else if (tone === "warn") el.classList.add("banner-warn");
  else if (tone === "error") el.classList.add("banner-error");
}

function buildDefaultFields(docType) {
  const schema = state.schemas[docType] || [];
  const defaults = {};
  for (const field of schema) {
    defaults[field.name] = field.default === undefined ? "" : field.default;
  }
  return defaults;
}

function applyOutputLanguageLocalization() {
  const ui = getUI();
  const outLabel = LANGUAGE_LABELS[state.outputLanguage] || state.outputLanguage;

  els.reviewHeading.textContent = ui.reviewHeading;
  els.resetFieldsBtn.textContent = ui.clearFields;
  els.refreshSessionLabel.textContent = ui.refreshLabel;
  els.correctionInput.placeholder = ui.correctionPlaceholder;
  els.applyCorrectionBtn.textContent = ui.apply;
  els.previewTitle.textContent = ui.previewTitle;
  els.previewFormatBadge.textContent = ui.previewFormat;
  els.outputLangBadge.textContent = ui.outputBadge(outLabel);

  if (!(state.mediaRecorder && state.mediaRecorder.state === "recording" && state.recordingTarget === "correction")) {
    els.correctMicLabel.textContent = ui.voiceCorrect;
  }

  renderCorrectionPresets();
  renderFieldsForm();
  updateMissingBanner();
}

function renderCorrectionPresets() {
  const ui = getUI();
  const presets = (ui.presets && ui.presets[state.documentType]) || [];
  els.correctionPresets.innerHTML = "";
  for (const text of presets) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip-btn";
    btn.textContent = text;
    btn.addEventListener("click", async () => {
      els.correctionInput.value = text;
      await handleApplyCorrection();
    });
    els.correctionPresets.appendChild(btn);
  }
}

function renderFieldsForm() {
  const schema = state.schemas[state.documentType] || [];
  els.fieldsForm.innerHTML = "";

  for (const field of schema) {
    const wrapper = document.createElement("div");
    wrapper.className = "field-group";
    if (isWideField(field.name)) {
      wrapper.classList.add("field-wide");
    }
    if (state.missingRecommended.includes(field.name)) {
      wrapper.classList.add("field-missing");
    }
    if (state.recentlyUpdatedKeys.has(field.name)) {
      wrapper.classList.add("field-updated");
    }

    const localizedLabel = formatFieldLabel(field.name);
    const label = document.createElement("label");
    label.setAttribute("for", `field_${field.name}`);
    label.textContent = localizedLabel;
    label.title = field.description;

    const input = document.createElement("input");
    input.id = `field_${field.name}`;
    input.name = field.name;
    input.type = field.type === "number" ? "number" : "text";
    input.placeholder = localizedLabel;

    const val = state.fields[field.name];
    input.value = val === null || val === undefined ? "" : String(val);

    input.addEventListener("input", () => {
      state.recentlyUpdatedKeys.delete(field.name);
      wrapper.classList.remove("field-updated");
      if (field.type === "number") {
        state.fields[field.name] = input.value === "" ? null : Number(input.value);
      } else {
        state.fields[field.name] = input.value;
      }
      scheduleRenderPreview();
    });

    wrapper.appendChild(label);
    wrapper.appendChild(input);
    els.fieldsForm.appendChild(wrapper);
  }
}

let renderTimer = null;
function scheduleRenderPreview() {
  clearTimeout(renderTimer);
  renderTimer = setTimeout(renderDocumentPreview, 180);
}

async function renderDocumentPreview() {
  els.renderErrorBadge.classList.add("hidden");
  try {
    const resp = await fetch("/api/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_type: state.documentType,
        output_language: state.outputLanguage,
        fields: state.fields,
        strict_required: false,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      els.renderErrorBadge.textContent = data.detail || "Validation error";
      els.renderErrorBadge.classList.remove("hidden");
      return;
    }
    els.documentPreview.innerHTML = data.html;
    state.missingRecommended = data.missing_recommended || [];
    updateMissingBanner();
  } catch (err) {
    els.renderErrorBadge.textContent = `Preview error: ${err.message}`;
    els.renderErrorBadge.classList.remove("hidden");
  }
}

function updateMissingBanner() {
  if (!state.missingRecommended.length) {
    showBanner(els.missingBanner, "");
    return;
  }
  const ui = getUI();
  const readable = state.missingRecommended.map(formatFieldLabel);
  showBanner(els.missingBanner, ui.missingBanner(readable), "warn");
}

async function handleExtract({ keepBanner = false } = {}) {
  const transcript = els.transcriptBox.value.trim();
  if (!transcript) {
    showBanner(els.sttBanner, "Please record voice, upload audio, or click Load Sample first.", "warn");
    return;
  }
  els.extractMeta.textContent = "Extracting…";
  try {
    const resp = await fetch("/api/extract", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_type: state.documentType,
        language: state.language,
        transcript,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showBanner(els.sttBanner, data.detail || "Extraction failed.", "error");
      els.extractMeta.textContent = "";
      return;
    }
    state.fields = data.fields;
    state.missingRecommended = data.missing_recommended || [];
    state.recentlyUpdatedKeys = new Set(data.extracted_keys || []);
    els.extractMeta.textContent = `${data.extracted_keys.length} fields populated (${data.extraction_method})`;

    if (data.warnings && data.warnings.length) {
      showBanner(els.sttBanner, data.warnings.join(" "), "warn");
    } else if (!keepBanner) {
      showBanner(
        els.sttBanner,
        `Populated ${data.extracted_keys.length} structured fields into the review form.`,
        "ok"
      );
    }
    renderFieldsForm();
    await renderDocumentPreview();
  } catch (err) {
    els.extractMeta.textContent = "";
    showBanner(els.sttBanner, `Extraction error: ${err.message}`, "error");
  }
}

async function handleApplyCorrection() {
  const ui = getUI();
  const correctionText = els.correctionInput.value.trim();
  if (!correctionText) return;
  els.correctionStatus.textContent = ui.applyingCorrection;
  try {
    const resp = await fetch("/api/correct", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_type: state.documentType,
        language: state.language,
        correction_text: correctionText,
        current_fields: state.fields,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      els.correctionStatus.textContent = data.detail || "Correction rejected.";
      return;
    }
    state.fields = data.fields;
    state.recentlyUpdatedKeys = new Set(data.updated_keys || []);
    if (data.updated_keys.length) {
      const readableKeys = data.updated_keys.map(formatFieldLabel);
      els.correctionStatus.textContent = ui.updatedFieldsMsg(readableKeys);
      els.correctionInput.value = "";
    } else {
      els.correctionStatus.textContent = ui.noCorrectionMatch;
    }
    renderFieldsForm();
    await renderDocumentPreview();
  } catch (err) {
    els.correctionStatus.textContent = `Error: ${err.message}`;
  }
}

function updateTimerDisplay() {
  const mins = String(Math.floor(state.elapsedSeconds / 60)).padStart(2, "0");
  const secs = String(state.elapsedSeconds % 60).padStart(2, "0");
  els.recordTimer.textContent = `${mins}:${secs}`;
}

function pickSupportedAudioMimeType() {
  if (typeof MediaRecorder === "undefined" || !MediaRecorder.isTypeSupported) {
    return { mimeType: "", extension: "webm" };
  }
  const candidates = [
    { mimeType: "audio/webm;codecs=opus", extension: "webm" },
    { mimeType: "audio/webm", extension: "webm" },
    { mimeType: "audio/ogg;codecs=opus", extension: "ogg" },
    { mimeType: "audio/mp4", extension: "mp4" },
  ];
  for (const item of candidates) {
    if (MediaRecorder.isTypeSupported(item.mimeType)) {
      return item;
    }
  }
  return { mimeType: "", extension: "webm" };
}

function setAudioPlaybackSource(blob) {
  if (state.playbackObjectUrl) {
    URL.revokeObjectURL(state.playbackObjectUrl);
    state.playbackObjectUrl = null;
  }
  if (!blob || blob.size === 0) {
    els.audioPlayback.classList.add("hidden");
    els.audioPlayback.removeAttribute("src");
    return;
  }
  state.playbackObjectUrl = URL.createObjectURL(blob);
  els.audioPlayback.src = state.playbackObjectUrl;
  els.audioPlayback.classList.remove("hidden");
}

function setTranscribingUI(active, target = "dictation") {
  state.isTranscribing = active;
  els.recordBtn.disabled = active;
  els.correctMicBtn.disabled = active;
  els.sttSpinner.classList.toggle("hidden", !(active && target === "dictation"));
  els.correctionSpinner.classList.toggle("hidden", !(active && target === "correction"));
}

function resetRecordingUI() {
  const ui = getUI();
  clearInterval(state.timerInterval);
  els.recordBtn.classList.remove("recording");
  els.recordBtnLabel.textContent = "Start Voice Dictation";
  els.correctMicBtn.classList.remove("recording");
  els.correctMicLabel.textContent = ui.voiceCorrect;
  els.recordingIndicator.classList.add("hidden");
  els.correctionRecordingIndicator.classList.add("hidden");
}

async function toggleRecording(target) {
  if (state.isTranscribing) return;

  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    try {
      if (typeof state.mediaRecorder.requestData === "function") {
        state.mediaRecorder.requestData();
      }
    } catch (_e) {
      // Ignore requestData errors on browsers that flush automatically on stop()
    }
    state.mediaRecorder.stop();
    return;
  }

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    const msg = "Microphone capture is unavailable in this browser context. Upload an audio file or click 'Load Sample'.";
    if (target === "correction") els.correctionStatus.textContent = msg;
    else showBanner(els.sttBanner, msg, "warn");
    return;
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    const picked = pickSupportedAudioMimeType();
    state.audioChunks = [];
    state.recordingTarget = target;
    state.recordingMimeType = picked.mimeType || "audio/webm";
    state.recordingExtension = picked.extension;

    const recorder = picked.mimeType
      ? new MediaRecorder(stream, { mimeType: picked.mimeType })
      : new MediaRecorder(stream);
    state.mediaRecorder = recorder;

    recorder.ondataavailable = (evt) => {
      if (evt.data && evt.data.size > 0) {
        state.audioChunks.push(evt.data);
      }
    };

    recorder.onstop = async () => {
      resetRecordingUI();
      stream.getTracks().forEach((t) => t.stop());
      const blobType = recorder.mimeType || state.recordingMimeType;
      const blob = new Blob(state.audioChunks, { type: blobType });
      const activeTarget = state.recordingTarget;
      state.mediaRecorder = null;

      if (blob.size === 0) {
        const emptyMsg = "No audio was captured. Please try speaking again.";
        if (activeTarget === "correction") els.correctionStatus.textContent = emptyMsg;
        else showBanner(els.sttBanner, emptyMsg, "warn");
        return;
      }

      if (activeTarget === "correction") {
        await uploadVoiceCorrection(blob, `correction.${state.recordingExtension}`);
      } else {
        setAudioPlaybackSource(blob);
        await uploadAndTranscribe(blob, `dictation.${state.recordingExtension}`);
      }
    };

    recorder.start(250);
    state.elapsedSeconds = 0;
    updateTimerDisplay();
    state.timerInterval = setInterval(() => {
      state.elapsedSeconds += 1;
      updateTimerDisplay();
    }, 1000);

    const ui = getUI();
    const langName = LANGUAGE_LABELS[state.language] || state.language;

    if (target === "correction") {
      els.correctMicBtn.classList.add("recording");
      els.correctMicLabel.textContent = ui.stopVoiceCorrect;
      els.correctionRecordingText.textContent = ui.listeningCorrection(langName);
      els.correctionRecordingIndicator.classList.remove("hidden");
      els.correctionStatus.textContent = "";
    } else {
      els.recordBtn.classList.add("recording");
      els.recordBtnLabel.textContent = "Stop Recording";
      els.recordingStatusText.textContent = `Listening in ${langName}… Click Stop Recording when done.`;
      els.recordingIndicator.classList.remove("hidden");
      showBanner(els.sttBanner, "");
    }
  } catch (err) {
    state.mediaRecorder = null;
    resetRecordingUI();
    const msg = `Microphone access denied or unavailable (${err.message}).`;
    if (target === "correction") els.correctionStatus.textContent = msg;
    else showBanner(els.sttBanner, `${msg} Upload an audio file or click 'Load Sample'.`, "warn");
  }
}

async function uploadAndTranscribe(audioBlob, filename) {
  const formData = new FormData();
  formData.append("file", audioBlob, filename);
  formData.append("language", state.language);

  setTranscribingUI(true, "dictation");
  showBanner(
    els.sttBanner,
    "Transcribing audio (please wait)…",
    "info"
  );
  try {
    const resp = await fetch("/api/transcribe", { method: "POST", body: formData });
    const data = await resp.json();

    if (!resp.ok) {
      showBanner(els.sttBanner, data.detail || "Transcription request failed.", "error");
      return;
    }

    if (data.status !== "ok") {
      showBanner(els.sttBanner, data.message || "Transcription failed.", "error");
      return;
    }

    if (!data.transcript) {
      showBanner(els.sttBanner, "Local Whisper returned an empty transcript. Try speaking closer to the mic.", "warn");
      return;
    }

    els.transcriptBox.value = data.transcript;
    showBanner(els.sttBanner, "Local Whisper transcription complete — extracting fields…", "ok");
    await handleExtract({ keepBanner: true });
  } catch (err) {
    showBanner(els.sttBanner, `Audio upload failed: ${err.message}`, "error");
  } finally {
    setTranscribingUI(false);
  }
}

async function uploadVoiceCorrection(audioBlob, filename) {
  const ui = getUI();
  const formData = new FormData();
  formData.append("file", audioBlob, filename);
  formData.append("document_type", state.documentType);
  formData.append("language", state.language);
  formData.append("current_fields_json", JSON.stringify(state.fields));

  setTranscribingUI(true, "correction");
  els.correctionStatus.textContent = ui.transcribingCorrection;
  try {
    const resp = await fetch("/api/correct-voice", { method: "POST", body: formData });
    const data = await resp.json();

    if (!resp.ok) {
      els.correctionStatus.textContent = data.detail || "Voice correction failed.";
      return;
    }

    if (data.transcript) {
      els.correctionInput.value = data.transcript;
    }

    if (data.status !== "ok") {
      els.correctionStatus.textContent = data.message || "Could not transcribe voice correction.";
      return;
    }

    state.fields = data.fields;
    state.recentlyUpdatedKeys = new Set(data.updated_keys || []);

    if (data.updated_keys && data.updated_keys.length) {
      const readableKeys = data.updated_keys.map(formatFieldLabel);
      els.correctionStatus.textContent = `${ui.updatedFieldsMsg(readableKeys)} ("${data.transcript}")`;
    } else {
      els.correctionStatus.textContent = `${ui.noCorrectionMatch} ("${data.transcript}")`;
    }

    renderFieldsForm();
    await renderDocumentPreview();
  } catch (err) {
    els.correctionStatus.textContent = `Voice correction upload failed: ${err.message}`;
  } finally {
    setTranscribingUI(false);
  }
}

async function initApp() {
  try {
    const [healthResp, samplesResp] = await Promise.all([
      fetch("/api/health"),
      fetch("/api/samples"),
    ]);
    const health = await healthResp.json();
    state.schemas = health.schemas || {};
    state.openaiConfigured = Boolean(health.openai_key_configured);
    state.samples = await samplesResp.json();

    if (health.stt_provider === "openai-whisper") {
      const modelTag = health.openai_whisper_model || "whisper-1";
      els.apiStatusText.textContent = `OpenAI Whisper Ready (${modelTag})`;
      els.apiStatusPill.className = "status-pill status-ok";
    } else if (health.local_whisper_ready) {
      const modelTag = health.whisper_model_size || "medium";
      els.apiStatusText.textContent = `Local Whisper Ready (${modelTag} · Offline)`;
      els.apiStatusPill.className = "status-pill status-ok";
    } else {
      els.apiStatusText.textContent = "Offline Demo Mode";
      els.apiStatusPill.className = "status-pill status-warn";
    }

    state.fields = buildDefaultFields(state.documentType);
    applyOutputLanguageLocalization();
    await renderDocumentPreview();
  } catch (err) {
    els.apiStatusText.textContent = "Backend unreachable";
    els.apiStatusPill.className = "status-pill status-warn";
    showBanner(els.sttBanner, `Failed to initialize: ${err.message}`, "error");
  }
}

els.docTypeSelect.addEventListener("change", async () => {
  state.documentType = els.docTypeSelect.value;
  state.fields = buildDefaultFields(state.documentType);
  state.recentlyUpdatedKeys.clear();
  els.extractMeta.textContent = "";
  els.correctionStatus.textContent = "";
  renderCorrectionPresets();
  renderFieldsForm();
  await renderDocumentPreview();
});

els.languageSelect.addEventListener("change", () => {
  state.language = els.languageSelect.value;
});

els.outputLangSelect.addEventListener("change", async () => {
  state.outputLanguage = els.outputLangSelect.value;
  applyOutputLanguageLocalization();
  await renderDocumentPreview();
});

els.audioFileInput.addEventListener("change", async (evt) => {
  const file = evt.target.files && evt.target.files[0];
  if (!file) return;
  setAudioPlaybackSource(file);
  await uploadAndTranscribe(file, file.name);
  evt.target.value = "";
});

els.loadSampleBtn.addEventListener("click", async () => {
  const sampleSet = state.samples[state.documentType] || {};
  els.transcriptBox.value = sampleSet[state.language] || sampleSet.en || "";
  await handleExtract();
});

els.recordBtn.addEventListener("click", () => toggleRecording("dictation"));
els.correctMicBtn.addEventListener("click", () => toggleRecording("correction"));
els.extractBtn.addEventListener("click", () => handleExtract());
els.applyCorrectionBtn.addEventListener("click", handleApplyCorrection);
els.correctionInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    handleApplyCorrection();
  }
});

async function resetSession() {
  if (state.mediaRecorder && state.mediaRecorder.state === "recording") {
    try {
      state.mediaRecorder.onstop = null;
      state.mediaRecorder.stop();
    } catch (_e) {
      // Ignore stop error during forced reset
    }
    state.mediaRecorder = null;
  }
  resetRecordingUI();
  setTranscribingUI(false);
  state.elapsedSeconds = 0;
  updateTimerDisplay();
  els.transcriptBox.value = "";
  els.correctionInput.value = "";
  els.extractMeta.textContent = "";
  els.correctionStatus.textContent = "";
  setAudioPlaybackSource(null);
  state.fields = buildDefaultFields(state.documentType);
  state.recentlyUpdatedKeys.clear();
  state.missingRecommended = [];
  renderFieldsForm();
  await renderDocumentPreview();
  const ui = getUI();
  showBanner(els.sttBanner, ui.sessionResetMsg, "ok");
}

els.refreshSessionBtn.addEventListener("click", resetSession);

els.resetFieldsBtn.addEventListener("click", async () => {
  state.fields = buildDefaultFields(state.documentType);
  state.recentlyUpdatedKeys.clear();
  els.correctionStatus.textContent = "";
  els.extractMeta.textContent = "";
  setAudioPlaybackSource(null);
  renderFieldsForm();
  await renderDocumentPreview();
});

els.printBtn.addEventListener("click", () => window.print());

initApp();
