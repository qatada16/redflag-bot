"""RedFlag Detector website: triage a new case, and review every case in the doctor's dashboard.

Run from the repo root:

    streamlit run website/app.py

Tab 1 runs the same interview and agent as the WhatsApp bot (follow-up questions, RAG, safety step).
Tab 2 lists every case from WhatsApp or this website, most urgent first (ESI 1, then risk score, then
newest), with the ESI level, the reasoning, the cited guideline sections and the SOAP note.
Tab 3 keeps each patient's history: one row per patient, and all their cases with full details.
Cases are read from case_records/, which is gitignored and holds no phone numbers: WhatsApp patients
are grouped by a hash of the sender, website patients by the name or ID typed in tab 1.
"""

from __future__ import annotations

import datetime
import hmac
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)                      # the LLM cache and the case records are relative to the repo root
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.modules import case_store                              # noqa: E402
from src.modules.action_plan.action_plan import LEVELS, level   # noqa: E402
from src.modules.red_flag_detection import agent                # noqa: E402
from src.modules.whatsapp import conversation                   # noqa: E402

CASE_DIR = Path(os.getenv("CASE_DIR") or ROOT / "case_records")
GUIDELINES = ROOT / "data" / "processed" / "guideline_sections.jsonl"
conversation.CASE_DIR = CASE_DIR

ESI_COLORS = {1: "#b91c1c", 2: "#c2410c", 3: "#b45309", 4: "#047857", 5: "#0e7490"}
VITALS = {"hr": ("Heart rate", "bpm"), "bp": ("Blood pressure", "mmHg"), "rr": ("Resp. rate", "/min"),
          "temp": ("Temperature", "°C"), "spo2": ("SpO₂", "%"), "avpu": ("AVPU", "")}
EXAMPLES = {
    "Chest pain": "My father has chest pain since 30 minutes. It goes to his left arm and he is sweating.",
    "Abdominal pain": "I have pain in my stomach on the right side since yesterday and a fever of 38.4.",
    "Twisted ankle": "I twisted my ankle playing football. I can walk on it, a little swelling.",
}

st.set_page_config(page_title="RedFlag Detector", page_icon="🏥", layout="wide",
                   initial_sidebar_state="collapsed")

st.markdown("""
<style>
  .main .block-container { padding: 1rem 2rem; max-width: 100%; }
  .app-header { background: linear-gradient(135deg, #2c5282, #2b6cb0); color: #fff; padding: 1.1rem 1.6rem;
                border-radius: 8px; margin-bottom: 1rem; }
  .app-header h2 { margin: 0; font-size: 1.5rem; color: #fff; }
  .app-header p { margin: .3rem 0 0; opacity: .92; font-size: .95rem; }
  .esi-badge { color: #fff; padding: .45rem 1.1rem; border-radius: 6px; font-weight: 700; display: inline-block;
               font-size: .95rem; }
  .esi-small { color: #fff; padding: .2rem .6rem; border-radius: 5px; font-weight: 700; font-size: .8rem; }
  .escalated { background: #fef3c7; border: 2px solid #f59e0b; color: #78350f; border-radius: 6px;
               padding: .6rem 1rem; margin: .6rem 0; font-weight: 600; }
  .box { border: 2px solid #e5e7eb; border-radius: 8px; padding: .9rem 1.1rem; margin: .6rem 0;
         background: #fff; color: #1f2937; }
  .box-head { font-weight: 700; font-size: .82rem; color: #374151; text-transform: uppercase;
              letter-spacing: .5px; margin-bottom: .4rem; }
  .turn-q { color: #1e40af; font-weight: 600; margin-top: .4rem; }
  .turn-a { color: #1f2937; margin-left: .8rem; }
  .tags { display: flex; flex-wrap: wrap; gap: .45rem; margin: .4rem 0; }
  .tag { background: #dbeafe; color: #1e40af; padding: .3rem .8rem; border-radius: 20px; font-size: .85rem;
         border: 1px solid #93c5fd; }
  .flag-box { background: #fee2e2; border: 2px solid #dc2626; border-radius: 6px; padding: .6rem 1rem; }
  .flag { color: #991b1b; font-weight: 600; padding: .2rem 0; font-size: .9rem; }
  .vital-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: .6rem; }
  .vital { background: #fff; border: 2px solid #e5e7eb; border-radius: 6px; padding: .7rem; text-align: center; }
  .vital-label { font-size: .75rem; color: #6b7280; font-weight: 600; text-transform: uppercase; }
  .vital-value { font-size: 1.3rem; font-weight: 700; color: #111827; }
  .vital-unit { font-size: .75rem; color: #9ca3af; margin-left: .2rem; }
  .action-box { background: linear-gradient(135deg, #fef3c7, #fde68a); border: 2px solid #f59e0b;
                border-radius: 8px; padding: 1rem 1.2rem; color: #451a03; font-weight: 500; margin: .6rem 0; }
  .action-head { font-weight: 700; color: #92400e; margin-bottom: .4rem; }
  .soap { border-left: 4px solid #6b7280; padding: .8rem 1.1rem; margin: .5rem 0; border-radius: 4px;
          color: #374151; font-size: .9rem; line-height: 1.6; }
  .soap-label { font-weight: 700; font-size: .9rem; margin-bottom: .3rem; letter-spacing: .5px; }
  .soap.s { border-left-color: #3b82f6; background: #eff6ff; } .soap.s .soap-label { color: #1e40af; }
  .soap.o { border-left-color: #059669; background: #ecfdf5; } .soap.o .soap-label { color: #047857; }
  .soap.a { border-left-color: #d97706; background: #fffbeb; } .soap.a .soap-label { color: #b45309; }
  .soap.p { border-left-color: #dc2626; background: #fef2f2; } .soap.p .soap-label { color: #b91c1c; }
  .cite { font-size: .85rem; color: #374151; padding: .25rem 0; border-bottom: 1px solid #f3f4f6; }
  .cite code { color: #1e40af; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def warm_up() -> bool:
    """Load the guideline search in the background once, so the first triage doesn't wait for it."""
    if os.getenv("WEBSITE_WARM_UP", "1") == "0":
        return False

    def load() -> None:
        try:
            from src.modules.retrieval.retrieve import retrieve
            retrieve("warm up")
        except Exception:
            pass                      # triage still works without retrieval; the agent reports it

    import threading
    threading.Thread(target=load, daemon=True).start()
    return True


@st.cache_data(ttl=3, show_spinner=False)
def shared_signature() -> tuple[int, float] | None:
    """(cases, newest change) in the shared case store, asked at most every 3 seconds. None if off or down."""
    return case_store.signature()


@st.cache_data(show_spinner=False)
def shared_cases(signature) -> list[dict]:
    """Every case in the shared store; fetched again only when its signature changes."""
    return case_store.load_all()


def shared_status() -> tuple[bool, str] | None:
    """For the page header: None when the store is off, else (reachable, sentence)."""
    if not case_store.enabled():
        return None
    sig = shared_signature()
    if sig is None:
        return False, "Shared case store not reachable: showing only the cases saved on this computer."
    return True, f"Shared case store connected, {plural(sig[0], 'case')} from the bot and the website."


def plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def storage_place() -> str:
    """Where the cases live, for the captions: the local folder, plus the shared store when it is on."""
    return "case_records/ and the shared case store" if case_store.enabled() else "case_records/"


def case_signature() -> tuple:
    """Local case files and the shared store: a cheap way to notice that a case was added."""
    if CASE_DIR.exists():
        files = list(CASE_DIR.glob("*.json"))
        local = (len(files), max((f.stat().st_mtime for f in files), default=0.0))
    else:
        local = (0, 0.0)
    return (local, shared_signature())


@st.fragment(run_every="5s")
def watch_for_new_cases() -> None:
    """Every 5 seconds, rerun the page if a case was added (e.g. from WhatsApp), so nobody has to refresh."""
    if st.session_state.get("live") and case_signature() != st.session_state.get("case_signature"):
        st.rerun()


def esc(value) -> str:
    """Escape anything a patient or the LLM wrote before it goes into HTML."""
    return html.escape(str(value if value is not None else "")).replace("\n", "<br>")


# ==================== DATA ====================

@st.cache_data
def guideline_titles() -> dict[str, str]:
    """Chunk id -> 'Document: section', for the cited sections. Empty if notebook 07 wasn't run."""
    titles = {}
    if GUIDELINES.exists():
        for line in GUIDELINES.read_text(encoding="utf-8").splitlines():
            chunk = json.loads(line)
            name = chunk.get("subsection") or chunk.get("section") or chunk.get("chapter") or ""
            titles[chunk["id"]] = f"{chunk.get('document', '')}: {name}"
    return titles


def prepare_case(record: dict, moment: float, fallback_id: str) -> dict | None:
    """A case record ready for the pages, or None if it isn't in the case format."""
    if "esi" not in record:               # skip files in another format
        return None
    try:
        record["esi"] = int(record["esi"])
    except (TypeError, ValueError):
        return None
    record.setdefault("case_id", fallback_id)
    record["_source"] = "Website" if record["case_id"].startswith("WEB_") else "WhatsApp"
    record["_mtime"] = moment
    record["_patient"] = patient_key(record)
    record["_label"] = patient_label(record)
    return record


def load_cases() -> list[dict]:
    """Cases from the shared store (every bot and website writes there) plus the local files.
    A case in both is shown once, from the store."""
    by_id: dict[str, dict] = {}
    sig = shared_signature()
    for record in (shared_cases(sig) if sig else []):
        case = prepare_case(record, record.get("_created", 0.0), "")
        if case:
            by_id[case["case_id"]] = case
    if CASE_DIR.exists():
        for path in CASE_DIR.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            case = prepare_case(record, path.stat().st_mtime, path.stem)
            if case and case["case_id"] not in by_id:
                by_id[case["case_id"]] = case
    return sorted(by_id.values(), key=lambda r: r["_mtime"], reverse=True)


# ---- patients and sorting -----------------------------------------------------------------------

SORT_URGENCY = "Most urgent first"
SORT_RECENT = "Most recent first"


def patient_key(record: dict) -> str:
    """What groups cases into one patient: the typed patient ID (website), or the sender hash (WhatsApp).
    A website case with neither stands alone."""
    explicit = str(record.get("patient_id") or "").strip().lower()
    if explicit:
        return explicit
    # Cases saved before patient_id existed: the sender hash is inside a WhatsApp case id (WA_<hash>_<time>)
    return conversation.patient_id_of(str(record.get("case_id", ""))) or str(record.get("case_id", ""))


def patient_label(record: dict) -> str:
    typed = str(record.get("patient_label") or "").strip()
    if typed:
        return typed
    case_id = str(record.get("case_id", ""))
    if case_id.startswith("WA_"):
        return f"WhatsApp patient {patient_key(record)}"
    return f"Walk-in {case_id.replace('WEB_', '')[-6:]}" if patient_key(record) == case_id else patient_key(record)


def risk_of(case: dict) -> float:
    try:
        return float(case.get("risk_score") or 0)
    except (TypeError, ValueError):
        return 0.0


def urgency_key(case: dict) -> tuple:
    """ESI 1 first, then the higher risk score, then the newer case."""
    return (case["esi"], -risk_of(case), -case["_mtime"])


def sort_cases(cases: list[dict], how: str) -> list[dict]:
    if how == SORT_URGENCY:
        return sorted(cases, key=urgency_key)
    return sorted(cases, key=lambda c: -c["_mtime"])


def group_patients(cases: list[dict]) -> list[dict]:
    """One entry per patient: all their cases (newest first), the latest one, and the worst ESI ever."""
    groups: dict[str, list[dict]] = {}
    for case in cases:
        groups.setdefault(case["_patient"], []).append(case)
    patients = []
    for key, items in groups.items():
        items = sorted(items, key=lambda c: -c["_mtime"])
        patients.append({"key": key, "label": items[0]["_label"], "cases": items, "latest": items[0],
                         "worst": min(c["esi"] for c in items)})
    return patients


def sort_patients(patients: list[dict], how: str) -> list[dict]:
    """By urgency: the patient whose LATEST case is most urgent comes first (their current state)."""
    if how == SORT_URGENCY:
        return sorted(patients, key=lambda p: urgency_key(p["latest"]))
    return sorted(patients, key=lambda p: -p["latest"]["_mtime"])


def patient_line(record: dict) -> str:
    facts = record.get("facts") or {}
    age = f"{facts['age']}y" if facts.get("age") is not None else "age ?"
    sex = {"male": "M", "female": "F"}.get(facts.get("sex"), "?")
    return f"{age} • {sex}"


def badge(esi: int, small: bool = False) -> str:
    name = LEVELS[level(esi)][0]
    css = "esi-small" if small else "esi-badge"
    return f"<span class='{css}' style='background:{ESI_COLORS.get(esi, '#6b7280')}'>ESI {esi} · {name}</span>"


def history_table(items: list[dict], current_id: str | None, target: str) -> None:
    """One patient's cases, newest first. "Open" puts that case id into st.session_state[target]."""
    header = st.columns([2, 4, 2, 1])
    for col, name in zip(header, ["Priority", "Patient's first message", "Received", ""]):
        col.markdown(f"**{name}**")
    for case in sorted(items, key=lambda c: -c["_mtime"]):
        row = st.columns([2, 4, 2, 1])
        row[0].markdown(badge(case["esi"], small=True) + (" ⬆️" if case.get("escalated") else ""),
                        unsafe_allow_html=True)
        first = case.get("first_message") or ""
        row[1].markdown(f"<small>{esc(first[:90] + ('…' if len(first) > 90 else ''))}</small>",
                        unsafe_allow_html=True)
        row[2].caption(f"{case['_source']} • {case.get('timestamp', '')}")
        shown = case["case_id"] == current_id
        if row[3].button("Shown" if shown else "Open", key=f"open_{target}_{case['case_id']}",
                         disabled=shown, use_container_width=True):
            st.session_state[target] = case["case_id"]
            st.rerun()


# ==================== CASE DETAIL (shared by both tabs) ====================

def render_case(record: dict) -> None:
    facts = record.get("facts") or {}
    head1, head2, head3 = st.columns([2, 2, 1])
    with head1:
        st.markdown(f"#### Case {esc(record.get('case_id'))}")
        st.caption(f"👤 {patient_label(record)}")
        st.markdown(badge(record["esi"]), unsafe_allow_html=True)
    with head2:
        st.metric("Patient", patient_line(record))
    with head3:
        st.metric("Risk score", f"{record.get('risk_score', '?')}/100")
        st.caption(f"{record.get('_source', '')} • {record.get('timestamp', '')}")

    if record.get("escalated"):
        st.markdown(f"<div class='escalated'>Raised by the safety step from ESI "
                    f"{esc(record.get('esi_before_safety'))} to ESI {record['esi']}. "
                    f"The reason is at the end of the reasoning below.</div>", unsafe_allow_html=True)
    if (record.get("meta") or {}).get("error"):
        st.warning(f"Warning: {record['meta']['error']}")

    left, right = st.columns([1.2, 1])
    with left:
        turns = "".join(f"<div class='turn-q'>Bot: {esc(t.get('question'))}</div>"
                        f"<div class='turn-a'>Patient: {esc(t.get('answer'))}</div>"
                        for t in record.get("turns") or [])
        st.markdown(f"<div class='box'><div class='box-head'>💬 Patient's own words</div>"
                    f"{esc(record.get('first_message'))}{turns}</div>", unsafe_allow_html=True)

        meta = record.get("meta") or {}
        findings = meta.get("emergency_findings") or []
        if meta.get("stop_reason") or findings:
            how = meta.get("stop_reason") or "?"
            lines = [f"Interview: {len(record.get('turns') or [])} answers recorded, ended because: {esc(how)}."]
            if meta.get("conditions"):
                lines.append("Conditions the knowledge base matched, used only to choose the questions "
                             "(not a diagnosis): " + esc(", ".join(meta["conditions"])) + ".")
            if findings:
                lines.append("Emergency rules that fired: " + esc("; ".join(findings)) + ".")
            st.markdown("<div class='box'><div class='box-head'>🧭 How the interview ended</div>"
                        + "<br>".join(lines) + "</div>", unsafe_allow_html=True)

        if facts.get("red_flags"):
            flags = "".join(f"<div class='flag'>⚠️ {esc(f)}</div>" for f in facts["red_flags"])
            st.markdown(f"**🚩 Red flags**<div class='flag-box'>{flags}</div>", unsafe_allow_html=True)

        vitals = {k: v for k, v in (facts.get("vitals") or {}).items() if k in VITALS and v not in ("", None)}
        if vitals:
            cells = "".join(f"<div class='vital'><div class='vital-label'>{VITALS[k][0]}</div>"
                            f"<div class='vital-value'>{esc(v)}<span class='vital-unit'>{VITALS[k][1]}</span>"
                            f"</div></div>" for k, v in vitals.items())
            st.markdown(f"**📊 Vital signs**<div class='vital-grid'>{cells}</div>", unsafe_allow_html=True)

    with right:
        if facts.get("symptoms"):
            tags = "".join(f"<span class='tag'>{esc(s)}</span>" for s in facts["symptoms"])
            st.markdown(f"**✅ Symptoms gathered**<div class='tags'>{tags}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='action-box'><div class='action-head'>📌 Message sent to the patient</div>"
                    f"{esc(record.get('patient_message'))}</div>", unsafe_allow_html=True)

        titles = guideline_titles()
        cited = record.get("citations") or []
        if cited:
            rows = "".join(f"<div class='cite'><code>{esc(c)}</code> {esc(titles.get(c, ''))}</div>" for c in cited)
            st.markdown(f"<div class='box'><div class='box-head'>📚 Guideline sections cited</div>{rows}</div>",
                        unsafe_allow_html=True)
        with st.expander("Step-by-step reasoning (ESI decision points)"):
            st.markdown(f"<div style='font-size:.9rem;line-height:1.6'>{esc(record.get('rationale'))}</div>",
                        unsafe_allow_html=True)

    st.markdown("##### 📋 SOAP note")
    soap = record.get("soap") or {}
    for row in ((("subjective", "S", "s"), ("objective", "O", "o")),
                (("assessment", "A", "a"), ("plan", "P", "p"))):   # S O / A P, in reading order
        for col, (key, letter, css) in zip(st.columns(2), row):
            with col:
                st.markdown(f"<div class='soap {css}'><div class='soap-label'>{letter} - {key.upper()}</div>"
                            f"{esc(soap.get(key) or 'Not documented')}</div>", unsafe_allow_html=True)


# ==================== TAB 1: TRIAGE A CASE ====================

def reset_chat() -> None:
    st.session_state.chat = []
    st.session_state.agent_state = None
    st.session_state.result_case = None


def run_agent(text: str) -> None:
    """Send one patient message to the agent and record its reply."""
    st.session_state.chat.append(("user", text))
    brain = conversation.interviewer()      # the same interview as WhatsApp (WHATSAPP_INTERVIEW in .env)
    try:
        state = st.session_state.agent_state
        if state is None and not st.session_state.ask:
            state = agent.start(text, use_rag=st.session_state.use_rag, max_questions=0)   # no interview
        elif state is None:
            state = brain.start(text, use_rag=st.session_state.use_rag)
        else:
            state = brain.answer(state, text)
    except Exception as e:      # never leave the user without a safe reply
        st.session_state.chat.append(("assistant", conversation.ERROR_REPLY))
        st.session_state.agent_state = None
        st.error(f"The agent failed: {e}")
        return

    if not state.get("done"):
        st.session_state.agent_state = state
        intro = conversation.FIRST_QUESTION_INTRO if len(st.session_state.chat) == 1 else ""
        st.session_state.chat.append(("assistant", intro + brain.reply_text(state)))
        return

    result = state["result"]
    st.session_state.chat.append(("assistant", result.patient_message or conversation.ERROR_REPLY))
    st.session_state.agent_state = None
    case_id = f"WEB_{int(time.time())}"
    label = " ".join(str(st.session_state.get("patient_label") or "").split())[:60]
    patient_id = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or None
    path = conversation.save_case(case_id, state, patient_id=patient_id, patient_label=label or None)
    record = json.loads(path.read_text(encoding="utf-8"))
    record["_source"] = "Website"
    st.session_state.result_case = record


def triage_tab() -> None:
    st.markdown("Describe the problem the way a patient would. The agent asks a few follow-up questions, "
                "then gives the triage level. **This is a triage aid, not a diagnosis.** If someone is not "
                "breathing, unconscious or bleeding heavily, call 1122 now.")

    opt1, opt2, opt3 = st.columns([1, 1, 1])
    started = bool(st.session_state.chat)
    opt1.toggle("Ask follow-up questions", key="ask", disabled=started,
                help="Off: triage straight from the first message, as in the evaluation.")
    opt2.toggle("Use guideline retrieval (RAG)", key="use_rag", disabled=started,
                help="Off: the LLM triages without the ESI handbook and IITT sections.")
    if opt3.button("🆕 New case", use_container_width=True):
        reset_chat()
        st.rerun()
    st.text_input("Patient name or ID (optional)", key="patient_label", disabled=started,
                  placeholder="e.g. Ali Khan, or a hospital number",
                  help="Cases with the same name or ID are kept together as one patient's history. "
                       "Clear it for a different patient. WhatsApp patients are grouped automatically.")

    if not started:
        st.caption("Or try an example:")
        cols = st.columns(len(EXAMPLES))
        for col, (name, text) in zip(cols, EXAMPLES.items()):
            if col.button(name, use_container_width=True):
                with st.spinner("Triaging…"):
                    run_agent(text)
                st.rerun()

    for role, text in st.session_state.chat:
        with st.chat_message(role):
            st.markdown(esc(text), unsafe_allow_html=True)

    finished = st.session_state.result_case is not None
    message = st.chat_input("Describe the problem in your own words" if not started else "Your answer",
                            disabled=finished)
    if message and message.strip():
        with st.spinner("Thinking…"):
            run_agent(message.strip())
        st.rerun()

    if finished:
        st.success("Triage finished. This is what the doctor sees (the patient only gets the message above).")
        render_case(st.session_state.result_case)


# ==================== TAB 2: CLINICAL DASHBOARD ====================

def dashboard_tab() -> None:
    cases = load_cases()
    if st.session_state.selected:
        match = [c for c in cases if c.get("case_id") == st.session_state.selected]
        if st.button("⬅️ Back to the list"):
            st.session_state.selected = None
            st.rerun()
        if match:
            render_case(match[0])
            history = [c for c in cases if c["_patient"] == match[0]["_patient"]]
            st.divider()
            st.markdown(f"##### 🗂️ Patient history: {esc(match[0]['_label'])}")
            if len(history) > 1:
                st.caption(f"{plural(len(history), 'case')} from this patient, newest first. Open one to see it in full.")
                history_table(history, match[0]["case_id"], "selected")
            else:
                st.caption("This is the only case from this patient so far.")
        else:
            st.warning(f"That case is no longer in {storage_place()}.")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Cases", len(cases))
    m2.metric("Critical (ESI 1-2)", sum(c["esi"] <= 2 for c in cases))
    m3.metric("Raised by the safety step", sum(bool(c.get("escalated")) for c in cases))
    m4.metric("From WhatsApp", sum(c["_source"] == "WhatsApp" for c in cases))

    f1, f2, f3, f4, f5 = st.columns([2, 2, 2, 2, 1])
    priority = f1.selectbox("Priority", ["All", "Critical (ESI 1-2)", "ESI 1", "ESI 2", "ESI 3", "ESI 4", "ESI 5"])
    source = f2.selectbox("Source", ["All", "WhatsApp", "Website"])
    period = f3.selectbox("Received", ["All time", "Last hour", "Last 6 hours", "Today"])
    order = f4.selectbox("Sort", [SORT_URGENCY, SORT_RECENT], key="sort_cases")
    if f5.button("🔄 Refresh", use_container_width=True):
        st.rerun()

    now = time.time()
    if priority == "Critical (ESI 1-2)":
        cases = [c for c in cases if c["esi"] <= 2]
    elif priority != "All":
        cases = [c for c in cases if c["esi"] == int(priority[-1])]
    if source != "All":
        cases = [c for c in cases if c["_source"] == source]
    if period == "Last hour":
        cases = [c for c in cases if now - c["_mtime"] < 3600]
    elif period == "Last 6 hours":
        cases = [c for c in cases if now - c["_mtime"] < 6 * 3600]
    elif period == "Today":
        today = datetime.date.today()
        cases = [c for c in cases if datetime.date.fromtimestamp(c["_mtime"]) == today]

    cases = sort_cases(cases, order)
    st.caption(f"Showing {plural(len(cases), 'case')}, {order.lower()}. Most urgent means ESI 1 first, then the higher "
               "risk score, then the newer case. Cases come from WhatsApp and from the Triage tab, and are "
               f"stored in {storage_place()}.")
    if not cases:
        st.info("No cases yet. Triage one in the first tab, or message the WhatsApp bot.")
        return

    header = st.columns([2, 4, 2, 2, 1])
    for col, name in zip(header, ["Priority", "Patient's first message", "Patient", "Received", ""]):
        col.markdown(f"**{name}**")
    for case in cases:
        row = st.columns([2, 4, 2, 2, 1])
        row[0].markdown(badge(case["esi"], small=True) + (" ⬆️" if case.get("escalated") else ""),
                        unsafe_allow_html=True)
        first = case.get("first_message") or ""
        row[1].markdown(f"<small>{esc(first[:90] + ('…' if len(first) > 90 else ''))}</small>",
                        unsafe_allow_html=True)
        row[2].caption(f"{case['_label']} • {patient_line(case)}")
        row[3].caption(f"{case['_source']} • {case.get('timestamp', '')}")
        if row[4].button("View", key=f"view_{case['case_id']}", use_container_width=True):
            st.session_state.selected = case["case_id"]
            st.rerun()


# ==================== TAB 3: PATIENTS (HISTORY) ====================

def patients_tab() -> None:
    cases = load_cases()
    patients = group_patients(cases)

    if st.session_state.patient_sel:
        patient = next((p for p in patients if p["key"] == st.session_state.patient_sel), None)
        if st.button("⬅️ Back to all patients"):
            st.session_state.patient_sel = None
            st.session_state.history_case = None
            st.rerun()
        if patient is None:
            st.warning(f"That patient is no longer in {storage_place()}.")
            return
        items = patient["cases"]                                   # newest first
        shown = next((c for c in items if c["case_id"] == st.session_state.history_case), items[0])
        st.markdown(f"#### 👤 {esc(patient['label'])}")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Cases for this patient", len(items))
        m2.metric("Latest priority", f"ESI {patient['latest']['esi']}")
        m3.metric("Most urgent ever", f"ESI {patient['worst']}")
        m4.metric("Last seen", patient["latest"].get("timestamp", "?"))
        st.caption(f"First seen {items[-1].get('timestamp', '?')} • latest details: "
                   f"{patient_line(patient['latest'])} • every case is kept in {storage_place()}")
        st.markdown("##### 🗂️ Case history")
        history_table(items, shown["case_id"], "history_case")
        st.divider()
        render_case(shown)
        return

    m1, m2, m3 = st.columns(3)
    m1.metric("Patients", len(patients))
    m2.metric("With more than one case", sum(len(p["cases"]) > 1 for p in patients))
    m3.metric("Critical now (latest ESI 1-2)", sum(p["latest"]["esi"] <= 2 for p in patients))

    f1, f2, f3 = st.columns([3, 2, 1])
    search = f1.text_input("Search by name or ID", key="patient_search")
    order = f2.selectbox("Sort", [SORT_URGENCY, SORT_RECENT], key="sort_patients")
    if f3.button("🔄 Refresh", key="refresh_patients", use_container_width=True):
        st.rerun()
    if search.strip():
        needle = search.strip().lower()
        patients = [p for p in patients if needle in p["label"].lower() or needle in p["key"].lower()]
    patients = sort_patients(patients, order)

    st.caption(f"Showing {plural(len(patients), 'patient')}, {order.lower()}, by the priority of each patient's latest "
               "case. WhatsApp patients are grouped automatically (no phone numbers are stored); website "
               "patients are grouped by the name or ID typed in the Triage tab.")
    if not patients:
        st.info("No patients yet. Triage a case in the first tab, or message the WhatsApp bot.")
        return

    header = st.columns([3, 2, 1.5, 2, 1])
    for col, name in zip(header, ["Patient", "Latest priority", "Cases", "Last seen", ""]):
        col.markdown(f"**{name}**")
    for patient in patients:
        latest = patient["latest"]
        row = st.columns([3, 2, 1.5, 2, 1])
        first = latest.get("first_message") or ""
        row[0].markdown(f"**{esc(patient['label'])}**<br><small>{esc(first[:70] + ('…' if len(first) > 70 else ''))}"
                        f"</small>", unsafe_allow_html=True)
        worse = (f"<br><small>worst ever: ESI {patient['worst']}</small>" if patient["worst"] < latest["esi"] else "")
        row[1].markdown(badge(latest["esi"], small=True) + (" ⬆️" if latest.get("escalated") else "") + worse,
                        unsafe_allow_html=True)
        row[2].caption(f"{len(patient['cases'])} case{'s' if len(patient['cases']) != 1 else ''}")
        row[3].caption(f"{latest['_source']} • {latest.get('timestamp', '')}")
        if row[4].button("History", key=f"patient_view_{patient['key']}", use_container_width=True):
            st.session_state.patient_sel = patient["key"]
            st.session_state.history_case = None
            st.rerun()


# ==================== MAIN ====================

def unlocked() -> bool:
    """True when no WEBSITE_PASSWORD is set (local use) or the visitor typed it in this session.

    The password lives in the host's secrets, never in the code: the published repository is public.
    """
    password = os.getenv("WEBSITE_PASSWORD", "")
    if not password or st.session_state.get("unlocked"):
        return True
    st.markdown("<div class='app-header'><h2>🏥 RedFlag Detector</h2>"
                "<p>Emergency triage with the ESI algorithm and the WHO IITT, grounded in the guidelines</p></div>",
                unsafe_allow_html=True)
    with st.form("login"):
        typed = st.text_input("Password", type="password")
        if st.form_submit_button("Open"):
            if hmac.compare_digest(typed.encode("utf-8"), password.encode("utf-8")):
                st.session_state.unlocked = True
                st.rerun()
            st.error("Wrong password.")
    return False


def main() -> None:
    if not unlocked():
        return
    st.session_state.setdefault("chat", [])
    st.session_state.setdefault("agent_state", None)
    st.session_state.setdefault("result_case", None)
    st.session_state.setdefault("selected", None)
    st.session_state.setdefault("patient_sel", None)
    st.session_state.setdefault("history_case", None)
    st.session_state.setdefault("ask", True)
    st.session_state.setdefault("use_rag", True)
    st.session_state.setdefault("live", True)
    st.session_state.case_signature = case_signature()      # the baseline the watcher compares with
    warm_up()

    st.markdown("<div class='app-header'><h2>🏥 RedFlag Detector</h2>"
                "<p>Emergency triage with the ESI algorithm and the WHO IITT, grounded in the guidelines</p></div>",
                unsafe_allow_html=True)

    live_col, status_col = st.columns([2, 5])
    live_col.toggle("🟢 Live: new cases appear by themselves", key="live",
                    help="Checks for new cases (for example from WhatsApp) every 5 seconds.")
    status = shared_status()
    if status:
        status_col.caption(("🟢 " if status[0] else "🟠 ") + status[1])
    watch_for_new_cases()

    triage, dashboard, patients = st.tabs(["🩺 Triage a case", "📋 Cases by urgency", "👥 Patients and history"])
    with triage:
        triage_tab()
    with dashboard:
        dashboard_tab()
    with patients:
        patients_tab()

    st.divider()
    st.caption("Clinical decision support for triage only. It never gives a diagnosis or treatment, "
               "and it is not validated for clinical use. Verify every decision.")


main()
