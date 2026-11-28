import operator
import time
import datetime
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Annotated, List, TypedDict, Dict, Union, Literal
from langgraph.graph import StateGraph, END
import google.genai as genai
from src.config.settings import Config
from src.modules.red_flag_detection import llm_errors
from src.data.data import RED_FLAG_CONDITIONS, IITT_CRITERIA

GEMINI_API_KEY = Config.API_KEY
GEMINI_MODEL = Config.GEMINI_MODEL
logger = logging.getLogger(__name__)

# Every successful LLM reply is cached on disk by prompt, so reruns cost no quota.
# Set LLM_CACHE=0 to turn it off. The folder is gitignored.
LLM_CACHE_DIR = Path(os.getenv("LLM_CACHE_DIR", ".cache/llm"))
LLM_CACHE_ON = os.getenv("LLM_CACHE", "1") != "0"

_client = None
_retired_models: set[str] = set()   # models that answered 404 since the server started
RETRY_WAIT_SECONDS = 2


def _get_client():
    """Create the Gemini client on first use, so importing this module needs no API key."""
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY, http_options=genai.types.HttpOptions(
            timeout=Config.GEMINI_TIMEOUT_S * 1000))
    return _client


def models_to_try() -> list[str]:
    """GEMINI_MODEL first, then GEMINI_FALLBACK_MODELS, skipping models Google has retired."""
    ordered = dict.fromkeys([GEMINI_MODEL, *Config.GEMINI_FALLBACK_MODELS])
    return [model for model in ordered if model not in _retired_models]


def _cache_path(prompt: str, model: str = GEMINI_MODEL) -> Path:
    key = hashlib.sha256(f"{model}\n{prompt}".encode("utf-8")).hexdigest()
    return LLM_CACHE_DIR / f"{key}.txt"


def _ask_model(model: str, prompt: str) -> str:
    text = _get_client().models.generate_content(model=model, contents=prompt).text.strip()
    if LLM_CACHE_ON:
        cached = _cache_path(prompt, model)
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(text, encoding="utf-8")
    return text


# --- LLM CALL ---
def call_llm(prompt: str, max_retries: int = 2) -> str:
    """Ask Gemini, moving down the model list when a model is retired, rate-limited or overloaded.

    Returns the reply text, or "ERROR: <cause>: <detail>" (see llm_errors) when every model failed.
    A wrong key stops at once: no other model would accept it either.
    """
    if not GEMINI_API_KEY:
        logger.error("GOOGLE_API_KEY is not set")
        return llm_errors.error_reply(llm_errors.BAD_KEY, "GOOGLE_API_KEY is not set")

    causes, last_error = [], None
    models = models_to_try()
    for model in models:
        cached = _cache_path(prompt, model)
        if LLM_CACHE_ON and cached.exists():
            return cached.read_text(encoding="utf-8")
        for attempt in range(max_retries):
            try:
                return _ask_model(model, prompt)
            except Exception as error:
                cause, last_error = llm_errors.classify(error), error
                logger.warning(f"Gemini {model} failed ({cause}), attempt {attempt + 1}: {error}")
                if cause == llm_errors.BAD_KEY:
                    return llm_errors.error_reply(cause, error)
                if cause == llm_errors.MODEL_GONE:
                    _retired_models.add(model)
                # Only a lost connection or the last model is worth waiting for: otherwise a busy or
                # rate-limited model just hands over to the next one
                retry = cause == llm_errors.NO_CONNECTION or (model == models[-1] and cause in (
                    llm_errors.BUSY, llm_errors.UNKNOWN))
                if not retry or attempt == max_retries - 1:
                    break
                time.sleep(RETRY_WAIT_SECONDS)
        causes.append(cause)

    cause = llm_errors.most_useful(causes) if causes else llm_errors.MODEL_GONE
    logger.error(f"Every Gemini model failed, reporting {cause}")
    return llm_errors.error_reply(cause, last_error or "no model left to try")

# --- STATE DEFINITION ---
class RedFlagState(TypedDict):
    patient_age: int
    patient_gender: str
    chief_complaint: str
    symptoms: Annotated[List[str], operator.add]
    risk_factors: Annotated[List[str], operator.add]
    vital_signs: Dict[str, str]
    matched_conditions: Annotated[List[dict], operator.add]
    risk_scores: Dict[str, int]
    questions_asked: Annotated[List[str], operator.add]
    answers: Annotated[List[str], operator.add]
    final_diagnosis: str
    critical_alert: bool
    immediate_actions: Annotated[List[str], operator.add]
    iitt_triage_level: str
    iitt_matched_criteria: Annotated[List[str], operator.add]

# --- IITT TRIAGE FUNCTIONS ---
# === COMPLETE FIXED VERSION OF core.py ===
# Replace the assess_iitt_triage function in your core.py with this version

def assess_iitt_triage(age: int, symptoms: List[str], vital_signs: Dict[str, str], gender: str = "Unknown") -> Dict:
    """
    Assess patient using IITT triage criteria.
    
    FIXED: Now uses fuzzy matching and better symptom recognition.
    """
    
    # Determine age category
    is_pediatric = age < 12
    age_category = "pediatric" if is_pediatric else "adult"
    
    iitt_data = IITT_CRITERIA[age_category]
    matched_criteria = []
    triage_level = "GREEN"  # Default low acuity
    
    # Normalize symptoms and answers for better matching
    symptoms_lower = [s.lower() for s in symptoms]
    symptoms_text = " ".join(symptoms_lower)  # Combined text for phrase matching
    
    # Normalize gender for checking
    gender_normalized = gender.upper() if gender else "UNKNOWN"
    is_female = gender_normalized in ['F', 'FEMALE']
    
    # === HELPER FUNCTION FOR FUZZY MATCHING ===
    def symptom_matches(criterion_text: str, symptom_list: List[str], combined_text: str) -> bool:
        """
        Check if criterion matches symptoms using multiple strategies:
        1. Exact phrase in combined text
        2. All key words present
        3. Synonym matching for common medical terms
        """
        criterion_lower = criterion_text.lower()
        
        # Strategy 1: Exact phrase match
        if criterion_lower in combined_text:
            return True
        
        # Strategy 2: Extract key medical terms and check if present
        # Define key term synonyms
        synonyms = {
            'chest pain': ['chest pain', 'chest discomfort', 'thoracic pain', 'cardiac pain', 'angina'],
            'diaphoresis': ['diaphoresis', 'sweating', 'sweaty', 'clammy', 'perspiration'],
            'shortness of breath': ['shortness of breath', 'dyspnea', 'difficulty breathing', 'breathless', 'sob'],
            'radiating': ['radiating', 'radiation', 'travels', 'spreads to', 'going to'],
            'arm': ['arm', 'shoulder', 'upper limb'],
            'jaw': ['jaw', 'mandible', 'chin'],
            'crushing': ['crushing', 'pressure', 'squeezing', 'tightness', 'heavy'],
            'sudden': ['sudden', 'acute', 'abrupt', 'rapid onset'],
            'severe': ['severe', 'intense', 'extreme', 'terrible', 'worst'],
            'altered mental status': ['altered mental status', 'confused', 'confusion', 'disoriented', 'agitated', 'sleepy', 'drowsy', 'unconscious'],
            'seizure': ['seizure', 'convulsion', 'fitting', 'shaking'],
            'unresponsive': ['unresponsive', 'unconscious', 'unresponsive to voice', 'not responding'],
            'severe bleeding': ['severe bleeding', 'hemorrhage', 'massive bleeding', 'uncontrolled bleeding'],
            'difficulty breathing': ['difficulty breathing', 'respiratory distress', 'labored breathing', 'struggling to breathe'],
        }
        
        # Check if criterion contains any key terms and if synonyms are present
        for key_term, synonym_list in synonyms.items():
            if key_term in criterion_lower:
                # Check if any synonym is in the combined symptoms
                if any(syn in combined_text for syn in synonym_list):
                    # For multi-component criteria, check if other parts are also present
                    # e.g., "chest pain with diaphoresis" needs both chest pain AND diaphoresis
                    if ' with ' in criterion_lower or ' and ' in criterion_lower:
                        parts = criterion_lower.replace(' with ', ' and ').split(' and ')
                        parts_matched = 0
                        for part in parts:
                            part = part.strip()
                            # Check if this part has a match
                            for other_term, other_synonyms in synonyms.items():
                                if other_term in part:
                                    if any(syn in combined_text for syn in other_synonyms):
                                        parts_matched += 1
                                        break
                        # If all parts matched, return True
                        if parts_matched >= len(parts):
                            return True
                    else:
                        # Single term criterion
                        return True
        
        # Strategy 3: Check for individual words (weak match, for backup)
        words = [w for w in criterion_lower.split() if len(w) > 3]  # Ignore short words
        if len(words) > 0:
            matched_words = sum(1 for word in words if word in combined_text)
            # If >60% of meaningful words match, consider it a match
            if matched_words / len(words) > 0.6:
                return True
        
        return False
    
    # === VITAL SIGNS CHECK ===
    vital_alerts = []
    if vital_signs:
        try:
            # Temperature check
            if vital_signs.get('temp'):
                temp = float(vital_signs['temp'])
                if temp < 36 or temp > 39:
                    vital_alerts.append(f"Temperature: {temp}°C (abnormal)")
                    if triage_level == "GREEN":
                        triage_level = "YELLOW"
            
            # SpO2 check - CRITICAL
            if vital_signs.get('spo2'):
                spo2 = float(vital_signs['spo2'])
                if spo2 < 90:
                    triage_level = "RED"
                    vital_alerts.append(f"SpO2: {spo2}% (CRITICAL - severe hypoxia)")
                elif spo2 < 92:
                    if triage_level == "GREEN":
                        triage_level = "YELLOW"
                    vital_alerts.append(f"SpO2: {spo2}% (concerning)")
            
            # Heart rate check
            if vital_signs.get('hr'):
                hr = int(vital_signs['hr'])
                hr_limits = iitt_data['high_risk_vitals']['HR']

                # Adult limits are {"low", "high"} too, so a plain isinstance(dict) check sent adults
                # into the pediatric table and the KeyError skipped the HR, RR and AVPU checks.
                if isinstance(hr_limits, dict) and 'low' not in hr_limits:
                    # Pediatric
                    if age < 1:
                        limits = hr_limits['<1_year']
                    elif age < 5:
                        limits = hr_limits['1-4_years']
                    else:
                        limits = hr_limits['5-12_years']
                    
                    if hr < limits['low'] or hr > limits['high']:
                        vital_alerts.append(f"HR: {hr} bpm (abnormal for age)")
                        if triage_level == "GREEN":
                            triage_level = "YELLOW"
                else:
                    # Adult
                    if hr < hr_limits['low'] or hr > hr_limits['high']:
                        vital_alerts.append(f"HR: {hr} bpm (abnormal)")
                        if triage_level == "GREEN":
                            triage_level = "YELLOW"
            
            # Respiratory rate check - IMPORTANT
            if vital_signs.get('rr'):
                rr = int(vital_signs['rr'])
                rr_limits = iitt_data['high_risk_vitals']['RR']

                if isinstance(rr_limits, dict) and 'low' not in rr_limits:
                    # Pediatric
                    if age < 1:
                        limits = rr_limits['<1_year']
                    elif age < 5:
                        limits = rr_limits['1-4_years']
                    else:
                        limits = rr_limits['5-12_years']
                    
                    if rr < limits['low'] or rr > limits['high']:
                        vital_alerts.append(f"RR: {rr} (abnormal for age)")
                        if triage_level == "GREEN":
                            triage_level = "YELLOW"
                else:
                    # Adult - FIX: RR > 24 or < 10 should trigger YELLOW
                    if rr < rr_limits['low']:
                        vital_alerts.append(f"RR: {rr} (dangerously low)")
                        if triage_level == "GREEN":
                            triage_level = "YELLOW"
                    elif rr > rr_limits['high']:
                        vital_alerts.append(f"RR: {rr} (elevated - possible respiratory distress)")
                        if triage_level == "GREEN":
                            triage_level = "YELLOW"
                            
            # AVPU check - NON-ALERT is RED
            if vital_signs.get('avpu'):
                avpu = vital_signs['avpu'].upper()
                if avpu in ['V', 'P', 'U']:
                    triage_level = "RED"
                    vital_alerts.append(f"AVPU: {avpu} (altered consciousness - CRITICAL)")
                    
        except Exception as e:
            print(f"Warning: Error checking vitals: {e}")
    
    if vital_alerts:
        matched_criteria.extend(vital_alerts)
    
    # === CHECK RED CRITERIA (life-threatening) ===
    for red_category in iitt_data['red_criteria']['immediate_resuscitation']:
        category_name = red_category['category']
        
        # Skip pregnancy-related criteria for non-females
        if 'pregnant' in category_name.lower() and not is_female:
            continue
        
        for criterion in red_category['criteria']:
            # Skip pregnancy keywords in criterion
            criterion_lower = criterion.lower()
            if any(keyword in criterion_lower for keyword in ['pregnant', 'pregnancy', 'eclampsia', 'labour']) and not is_female:
                continue
            
            # Use fuzzy matching
            if symptom_matches(criterion, symptoms_lower, symptoms_text):
                triage_level = "RED"
                matched_criteria.append(f"🚨 RED: {criterion} ({category_name})")
    
    # === CHECK YELLOW CRITERIA (urgent) if not already RED ===
    if triage_level != "RED":
        for yellow_category in iitt_data['yellow_criteria']['clinical_treatment_area']:
            category_name = yellow_category['category']
            
            # Skip pregnancy-related criteria for non-females
            if 'pregnant' in category_name.lower() and not is_female:
                continue
            
            for criterion in yellow_category['criteria']:
                # Skip pregnancy keywords
                criterion_lower = criterion.lower()
                if any(keyword in criterion_lower for keyword in ['pregnant', 'pregnancy', 'eclampsia', 'labour']) and not is_female:
                    continue
                
                # Use fuzzy matching
                if symptom_matches(criterion, symptoms_lower, symptoms_text):
                    if triage_level != "YELLOW":
                        triage_level = "YELLOW"
                    matched_criteria.append(f"⚠️ YELLOW: {criterion} ({category_name})")
    
    return {
        "triage_level": triage_level,
        "matched_criteria": matched_criteria,
        "age_category": age_category
    }
# --- HELPER FUNCTIONS ---
def calculate_match_score(condition: dict, symptoms: List[str], risk_factors: List[str]) -> int:
    """Calculate how well symptoms match a condition."""
    score = 0
    symptoms_lower = [s.lower() for s in symptoms]
    risk_factors_lower = [r.lower() for r in risk_factors]
    
    # Check classic triad (highest weight)
    triad_matches = 0
    for triad_item in condition["classic_triad"]:
        if any(triad_item.lower() in s for s in symptoms_lower):
            triad_matches += 1
    score += triad_matches * 15
    
    # Check primary symptoms
    for primary in condition["symptoms"]["primary"]:
        if any(primary in s for s in symptoms_lower):
            score += 10
    
    # Check associated symptoms
    for assoc in condition["symptoms"]["associated"]:
        if any(assoc in s for s in symptoms_lower):
            score += 5
    
    # Check risk factors
    for rf in condition.get("risk_factors", []):
        if any(rf in r for r in risk_factors_lower):
            score += 3
    
    return score

# --- NODES ---
def symptom_extractor_node(state: RedFlagState) -> dict:
    """Extract and normalize symptoms from chief complaint using LLM."""
    
    prompt = f"""You are a medical AI extracting symptoms from patient presentation.

Patient: {state['patient_age']}yo {state['patient_gender']}
Chief Complaint: "{state['chief_complaint']}"

Extract ALL symptoms mentioned. Include:
- Primary symptoms
- Associated symptoms  
- Timing (sudden, gradual, etc.)
- Radiation/location
- Quality descriptors

Return ONLY a JSON array of normalized symptoms.
Example: ["sudden severe chest pain", "radiating to left arm", "diaphoresis", "nausea", "shortness of breath"]

JSON array only:"""

    response = call_llm(prompt)
    
    try:
        clean = response.replace("```json", "").replace("```", "").strip()
        symptoms = json.loads(clean)
    except:
        # Fallback: basic parsing
        symptoms = [s.strip() for s in state['chief_complaint'].lower().split(',')]
    
    return {"symptoms": symptoms}

def iitt_triage_node(state: RedFlagState) -> dict:
    """
    Apply IITT triage criteria.
    
    FIXED: Now passes gender to assess_iitt_triage.
    """
    
    iitt_result = assess_iitt_triage(
        state['patient_age'],
        state['symptoms'],
        state['vital_signs'],
        state['patient_gender']  # *** FIX: Pass gender ***
    )
    
    return {
        "iitt_triage_level": iitt_result['triage_level'],
        "iitt_matched_criteria": iitt_result['matched_criteria']
    }

def condition_matcher_node(state: RedFlagState) -> dict:
    """Match symptoms to red flag conditions."""
    
    matched = []
    risk_scores = {}
    
    # Check all conditions across all categories
    for category, conditions in RED_FLAG_CONDITIONS.items():
        for condition in conditions:
            score = calculate_match_score(condition, state['symptoms'], state['risk_factors'])
            
            # Threshold for consideration
            if score >= 15:  # At least 1 triad item or 2 primary symptoms
                matched.append({
                    **condition,
                    'category': category.upper(),
                    'match_score': score
                })
                risk_scores[condition['id']] = score
    
    # Sort by match score
    matched.sort(key=lambda x: x['match_score'], reverse=True)
    
    return {
        "matched_conditions": matched[:5],  # Top 5
        "risk_scores": risk_scores
    }

def question_generator_node(state: RedFlagState) -> dict:
    """Generate targeted questions for top matched conditions."""
    
    if not state['matched_conditions']:
        return {
            "questions_asked": ["Unable to generate questions - no conditions matched"]
        }
    
    # Get top 3 conditions
    top_conditions = state['matched_conditions'][:3]
    
    # Generate questions using LLM
    conditions_summary = []
    for cond in top_conditions:
        conditions_summary.append({
            "name": cond['name'],
            "classic_triad": cond['classic_triad'],
            "key_symptoms": cond['symptoms']['primary'][:3]
        })
    
    prompt = f"""You are an emergency medicine physician conducting a focused clinical interview.

Patient: {state['patient_age']}yo {state['patient_gender']}
Chief Complaint: {state['chief_complaint']}

Top suspected conditions:
{json.dumps(conditions_summary, indent=2)}

Generate 5-7 focused questions to help confirm or rule out these conditions.
Questions should be:
- Direct and clear
- Yes/No or short answer format
- Clinically relevant for red flag detection
- Progressively narrow the differential

Return ONLY a JSON array of question strings.
Example: ["When did the pain start?", "Is the pain radiating anywhere?", "Are you sweating profusely?"]

JSON array only:"""

    response = call_llm(prompt)
    
    try:
        clean = response.replace("```json", "").replace("```", "").strip()
        questions = json.loads(clean)
    except:
        # Fallback: generate from condition data
        questions = []
        for cond in top_conditions[:2]:
            questions.append(f"Do you have {cond['classic_triad'][0].lower()}?")
            if len(cond['classic_triad']) > 1:
                questions.append(f"Any {cond['classic_triad'][1].lower()}?")
    
    return {"questions_asked": questions[:7]}

def answer_processor_node(state: RedFlagState) -> dict:
    """Process answers and update symptom list.

    The condition matcher searches symptoms for keywords, so:
    - "yes" to "Are you sweating?" adds the question itself as a finding (it used to be thrown away)
    - "no" adds nothing, so the question's keywords can't count as a symptom
    - any longer answer is added as it is
    """
    yes_words = {"yes", "y", "yeah", "yep", "sure", "ha", "haan", "han", "ji", "jee"}
    no_words = {"no", "n", "nope", "nahi", "nahin", "not answered"}
    new_symptoms = []
    questions = state.get('questions_asked') or []

    for question, answer in zip(questions, state.get('answers') or []):
        answer_clean = answer.strip().lower().rstrip(".!")
        if not answer_clean or answer_clean in no_words:
            continue
        if answer_clean in yes_words:
            new_symptoms.append(question.lower().rstrip("?"))
        else:
            new_symptoms.append(answer_clean)

    return {"symptoms": new_symptoms}

def assessment_node(state: RedFlagState) -> dict:
    """Generate final clinical assessment and recommendations."""
    
    # Build IITT section
    iitt_section = []
    iitt_section.append("=" * 80)
    iitt_section.append("🏥 IITT TRIAGE ASSESSMENT")
    iitt_section.append("=" * 80)
    
    triage_color = state.get('iitt_triage_level', 'GREEN')
    if triage_color == 'RED':
        iitt_section.append("🚨 TRIAGE LEVEL: RED - MOVE TO HIGH ACUITY RESUSCITATION AREA IMMEDIATELY")
    elif triage_color == 'YELLOW':
        iitt_section.append("⚠️  TRIAGE LEVEL: YELLOW - MOVE TO CLINICAL TREATMENT AREA")
    else:
        iitt_section.append("✅ TRIAGE LEVEL: GREEN - MOVE TO LOW ACUITY OR WAITING AREA")
    
    iitt_section.append("")
    if state.get('iitt_matched_criteria'):
        iitt_section.append("IITT Criteria Matched:")
        for criterion in state['iitt_matched_criteria']:
            iitt_section.append(f"   • {criterion}")
    iitt_section.append("")
    
    if not state['matched_conditions']:
        report_lines = iitt_section + [
            "=" * 80,
            "⚠️ No critical red flag conditions identified based on current information.",
            "",
            "Recommendation: Consider differential diagnosis and standard workup.",
            "=" * 80
        ]
        return {
            "final_diagnosis": "\n".join(report_lines),
            "critical_alert": False
        }
    
    top_condition = state['matched_conditions'][0]
    
    # Build comprehensive report
    report_lines = iitt_section + [
        "=" * 80,
        f"🚨 RED FLAG ALERT: {top_condition['name']}",
        "=" * 80,
        "",
        f"📊 MATCH CONFIDENCE: {top_condition['match_score']}% | SEVERITY: {top_condition['severity']}",
        f"📁 CATEGORY: {top_condition['category']}",
        "",
        f"{top_condition['time_critical']}",
        "",
        "🎯 CLASSIC PRESENTATION:",
    ]
    
    for i, item in enumerate(top_condition['classic_triad'], 1):
        report_lines.append(f"   {i}. {item}")
    
    report_lines.extend([
        "",
        "🔬 IMMEDIATE INVESTIGATIONS:",
    ])
    for inv in top_condition['investigations'][:5]:
        report_lines.append(f"   • {inv}")
    
    report_lines.extend([
        "",
        "💊 IMMEDIATE MANAGEMENT:",
    ])
    for mgmt in top_condition['immediate_management'][:8]:
        report_lines.append(f"   • {mgmt}")
    
    report_lines.extend([
        "",
        "🔄 DIFFERENTIAL DIAGNOSIS TO CONSIDER:",
    ])
    for diff in top_condition['differential']:
        report_lines.append(f"   • {diff}")
    
    if len(state['matched_conditions']) > 1:
        report_lines.extend([
            "",
            "⚠️  ALSO CONSIDER (Other possibilities):",
        ])
        for cond in state['matched_conditions'][1:4]:
            report_lines.append(f"   • {cond['name']} (Match: {cond['match_score']}%)")
    
    # Add IITT mapping if available
    if top_condition.get('iitt_mapping'):
        report_lines.extend([
            "",
            "🔗 IITT CRITERIA CORRELATION:",
        ])
        for iitt_map in top_condition['iitt_mapping']:
            report_lines.append(f"   • {iitt_map}")
    
    report_lines.extend([
        "",
        "📈 MORTALITY/PROGNOSIS:",
        f"   {top_condition['mortality']}",
        "",
        "=" * 80,
        "⚠️  CLINICAL DECISION SUPPORT TOOL - USE CLINICAL JUDGMENT",
        "=" * 80
    ])
    
    final_text = "\n".join(report_lines)
    is_critical = "LIFE-THREATENING" in top_condition['severity']
    
    # Extract immediate actions
    immediate = top_condition['immediate_management'][:5]
    
    return {
        "final_diagnosis": final_text,
        "critical_alert": is_critical,
        "immediate_actions": immediate
    }

# --- GRAPH CONSTRUCTION ---
def build_red_flag_graph():
    """Build the diagnostic graph."""
    builder = StateGraph(RedFlagState)
    
    builder.add_node("extract", symptom_extractor_node)
    builder.add_node("iitt_triage", iitt_triage_node)
    builder.add_node("match", condition_matcher_node)
    builder.add_node("question", question_generator_node)
    builder.add_node("process_answers", answer_processor_node)
    builder.add_node("assess", assessment_node)
    
    builder.set_entry_point("extract")
    builder.add_edge("extract", "iitt_triage")
    builder.add_edge("iitt_triage", "match")
    builder.add_edge("match", "question")
    builder.add_edge("question", END)
    
    builder.add_edge("process_answers", "match")
    builder.add_edge("assess", END)
    
    return builder.compile()

# --- EXECUTION ---
def run_red_flag_detector():
    """Main execution function."""
    print("=" * 80)
    print("🚨 RED FLAG DISEASE DETECTION AGENT + IITT TRIAGE")
    print("AI-Powered Clinical Decision Support for Emergency Medicine")
    print("Integrated with WHO/ICRC/MSF Interagency Integrated Triage Tool")
    print("=" * 80)
    print()
    
    # Get patient demographics
    while True:
        try:
            age = int(input("Patient Age: ").strip())
            if 0 <= age <= 120:
                break
            print("Please enter valid age (0-120)")
        except ValueError:
            print("Please enter a number")
    
    gender = input("Gender (M/F/Other): ").strip().upper()
    if gender not in ['M', 'F', 'MALE', 'FEMALE', 'OTHER']:
        gender = "Unknown"
    
    print("\n" + "-" * 80)
    print("CHIEF COMPLAINT")
    print("-" * 80)
    print("Describe the patient's main symptoms:")
    print("Example: 'Sudden severe chest pain radiating to left arm with sweating'")
    print()
    
    chief_complaint = input("Chief Complaint: ").strip()
    
    if not chief_complaint:
        print("❌ No symptoms provided. Exiting.")
        return
    
    # Risk factors
    print("\n" + "-" * 80)
    print("RISK FACTORS (Optional - Press Enter to skip)")
    print("-" * 80)
    print("Enter risk factors separated by commas:")
    print("Example: hypertension, diabetes, smoking, family history of heart disease")
    print()
    
    risk_input = input("Risk Factors: ").strip()
    risk_factors = [r.strip() for r in risk_input.split(",")] if risk_input else []
    
    # Vital signs
    print("\n" + "-" * 80)
    print("VITAL SIGNS (Recommended for accurate IITT triage)")
    print("-" * 80)
    
    vital_signs = {}
    vital_signs['hr'] = input("Heart Rate (bpm) [Press Enter to skip]: ").strip()
    vital_signs['bp'] = input("Blood Pressure (mmHg) [Press Enter to skip]: ").strip()
    vital_signs['rr'] = input("Respiratory Rate [Press Enter to skip]: ").strip()
    vital_signs['temp'] = input("Temperature (°C) [Press Enter to skip]: ").strip()
    vital_signs['spo2'] = input("SpO2 (%) [Press Enter to skip]: ").strip()
    
    # AVPU assessment
    print("\nAVPU Level (Alert/Voice/Pain/Unresponsive):")
    print("  A = Alert and responsive")
    print("  V = Responds to voice")
    print("  P = Responds to pain only")
    print("  U = Unresponsive")
    avpu = input("AVPU [Press Enter for 'A']: ").strip().upper() or 'A'
    vital_signs['avpu'] = avpu
    
    # Initialize state
    state = {
        "patient_age": age,
        "patient_gender": gender,
        "chief_complaint": chief_complaint,
        "symptoms": [],
        "risk_factors": risk_factors,
        "vital_signs": vital_signs,
        "matched_conditions": [],
        "risk_scores": {},
        "questions_asked": [],
        "answers": [],
        "final_diagnosis": "",
        "critical_alert": False,
        "immediate_actions": [],
        "iitt_triage_level": "",
        "iitt_matched_criteria": []
    }
    
    print("\n" + "=" * 80)
    print("🔍 ANALYZING PRESENTATION...")
    print("=" * 80)
    print()
    
    # Build graph
    app = build_red_flag_graph()
    
    # Initial analysis and question generation
    result = app.invoke(state)
    state.update(result)
    
    # Display IITT triage result immediately
    print("\n" + "=" * 80)
    print("🏥 IMMEDIATE IITT TRIAGE RESULT")
    print("=" * 80)
    
    triage_level = state.get('iitt_triage_level', 'GREEN')
    if triage_level == 'RED':
        print("🚨 TRIAGE: RED - IMMEDIATE RESUSCITATION REQUIRED")
        print("   → MOVE TO HIGH ACUITY RESUSCITATION AREA IMMEDIATELY")
    elif triage_level == 'YELLOW':
        print("⚠️  TRIAGE: YELLOW - URGENT CLINICAL TREATMENT")
        print("   → MOVE TO CLINICAL TREATMENT AREA")
    else:
        print("✅ TRIAGE: GREEN - LOW ACUITY")
        print("   → MOVE TO LOW ACUITY OR WAITING AREA")
    
    if state.get('iitt_matched_criteria'):
        print("\nMatched IITT Criteria:")
        for criterion in state['iitt_matched_criteria'][:5]:
            print(f"   • {criterion}")
    
    print("=" * 80)
    
    # INTERVIEW PHASE
    if state.get('questions_asked') and state['questions_asked'][0] != "Unable to generate questions - no conditions matched":
        print("\n" + "=" * 80)
        print("📋 FOCUSED CLINICAL INTERVIEW")
        print("=" * 80)
        print("Answer the following questions to help narrow the diagnosis:")
        print("(You can answer with details or just yes/no)")
        print()
        
        answers = []
        for i, question in enumerate(state['questions_asked'], 1):
            print(f"\n[Question {i}/{len(state['questions_asked'])}]")
            answer = input(f"❓ {question}\n   Answer: ").strip()
            
            if not answer:
                answer = "Not answered"
            
            answers.append(answer)
        
        state['answers'] = answers
        
        # Process answers and re-match
        print("\n" + "=" * 80)
        print("🔄 RE-ANALYZING WITH NEW INFORMATION...")
        print("=" * 80)
        
        # Create new graph for answer processing
        builder2 = StateGraph(RedFlagState)
        builder2.add_node("process", answer_processor_node)
        builder2.add_node("rematch", condition_matcher_node)
        builder2.add_node("final_assess", assessment_node)
        
        builder2.set_entry_point("process")
        builder2.add_edge("process", "rematch")
        builder2.add_edge("rematch", "final_assess")
        builder2.add_edge("final_assess", END)
        
        app2 = builder2.compile()
        final_result = app2.invoke(state)
        state.update(final_result)
    else:
        # No interview, go straight to assessment
        builder3 = StateGraph(RedFlagState)
        builder3.add_node("assess", assessment_node)
        builder3.set_entry_point("assess")
        builder3.add_edge("assess", END)
        
        app3 = builder3.compile()
        final_result = app3.invoke(state)
        state.update(final_result)
    
    # Display concise result: triage level + immediate actions only
    print("\n")
    triage_level = state.get('iitt_triage_level', 'GREEN')
    if triage_level == 'RED':
        print("🚨 TRIAGE: RED - IMMEDIATE RESUSCITATION REQUIRED")
    elif triage_level == 'YELLOW':
        print("⚠️  TRIAGE: YELLOW - URGENT CLINICAL TREATMENT")
    else:
        print("✅ TRIAGE: GREEN - LOW ACUITY")

    # Summary of key actions (concise)
    if state.get('immediate_actions'):
        print("\n" + "=" * 80)
        print("⚡ IMMEDIATE ACTIONS REQUIRED:")
        print("=" * 80)
        for i, action in enumerate(state['immediate_actions'], 1):
            print(f"{i}. {action}")
        print("=" * 80)
    
    # --- SAVE FOR DASHBOARD ---
    print("\n" + "="*80)
    print("💾 SAVING CASE FOR DOCTOR...")

    # 1. Translate Terminal Colors to PDF Categories
    raw_level = state.get('iitt_triage_level', 'GREEN')
    pdf_triage_level = "STANDARD"
    
    if raw_level == 'RED':
        pdf_triage_level = "IMMEDIATE"
    elif raw_level == 'YELLOW':
        pdf_triage_level = "VERY URGENT"
    elif raw_level == 'GREEN':
        pdf_triage_level = "STANDARD"

    # 2. Construct Clean SOAP Note
    top_diagnosis = state.get('matched_conditions', [{}])[0].get('name', 'Undiagnosed') if state.get('matched_conditions') else "Undetermined"
    
    clean_soap = {
        "subjective": f"Patient ({state.get('patient_age')} {state.get('patient_gender')}) reports: {state.get('chief_complaint')}.",
        "objective": f"Vitals: SpO2 {state.get('vital_signs', {}).get('spo2','N/A')}%, HR {state.get('vital_signs', {}).get('hr','N/A')}.",
        "assessment": f"{pdf_triage_level} PRIORITY. Suspected {top_diagnosis}.",
        "plan": f"Referral to {pdf_triage_level} care. Monitor for: {', '.join(state.get('iitt_matched_criteria', [])[:3])}."
    }

    # 3. Build the Payload
    case_payload = {
        "case_id": f"CASE_{int(time.time())}", 
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "patient_age": state.get('patient_age', 0),
        "patient_gender": state.get('patient_gender', 'Unknown'),
        "chief_complaint": state.get('chief_complaint', 'N/A'),
        "language": "English (Terminal)",
        "triage_level": pdf_triage_level, 
        "likely_diagnosis": top_diagnosis,
        "red_flags": state.get('iitt_matched_criteria', []),
        "identified_symptoms": state.get('symptoms', []),
        "vital_signs": state.get('vital_signs', {}),
        "soap_note": clean_soap,
        "action_plan": "\n".join(state.get('immediate_actions', ["Consult Doctor"]))
    }

    # 4. Save
    folder_path = "case_records"
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        
    filename = f"{folder_path}/{case_payload['case_id']}.json"
    
    with open(filename, "w") as f:
        json.dump(case_payload, f, indent=4)
        
    print(f"✅ SUCCESS: Data formatted & sent to Dashboard.")
    print(f"📁 File: {filename}")
    print("="*80)

# --- UTILITY FUNCTIONS ---
def print_iitt_reference():
    """Print IITT reference guide."""
    print("\n" + "=" * 80)
    print("📖 IITT REFERENCE GUIDE")
    print("=" * 80)
    print()
    print("HIGH-RISK TRAUMA CRITERIA:")
    print("  General:")
    print("    • Fall from twice person's height")
    print("    • Penetrating trauma (excluding distal to knee/elbow with bleeding controlled)")
    print("    • Polytrauma (injuries in multiple body areas)")
    print("    • Patient with bleeding disorder or on anticoagulation")
    print("    • Pregnant")
    print("    • Crush injury")
    print()
    print("  Road Traffic:")
    print("    • High speed motor vehicle crash")
    print("    • Pedestrian or cyclist hit by vehicle")
    print("    • Motor vehicle crash without seatbelt")
    print("    • Trapped or thrown from vehicle (including motorcycle)")
    print("    • Other person in same vehicle died at scene")
    print()
    print("SIGNS OF RESPIRATORY DISTRESS:")
    print("  Adult:")
    print("    • Very fast or very slow breathing")
    print("    • Inability to talk or walk unaided")
    print("    • Accessory muscle use (neck, intercostal, abdominal)")
    print("    • Confused, sleepy or agitated")
    print()
    print("  Child:")
    print("    • Very fast breathing")
    print("    • Inability to talk, eat or breastfeed")
    print("    • Nasal flaring, grunting")
    print("    • Accessory muscle use (head nodding, chest indrawing)")
    print()
    print("MAJOR BURNS:")
    print("    • Greater than 15% body surface area (partial/full thickness)")
    print("    • Circumferential or involving face or neck")
    print("    • Inhalation injury")
    print("    • Any burn in age <2 or age >70")
    print()
    print("THREATENED LIMB:")
    print("    • Pulseless limb OR")
    print("    • Painful limb with one of: pale, weak, numb, or massive swelling after trauma")
    print()
    print("=" * 80)


if __name__ == "__main__":
    try:
        # Ask if user wants to see reference guide
        print("Would you like to see the IITT Reference Guide before starting?")
        show_ref = input("(y/n): ").strip().lower()
        if show_ref == 'y':
            print_iitt_reference()
            input("\nPress Enter to continue to assessment...")
        
        run_red_flag_detector()
    except KeyboardInterrupt:
        print("\n\n❌ Session interrupted.")
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        print("Please contact technical support.")