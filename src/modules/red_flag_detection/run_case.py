"""Run one case through triage without WhatsApp. Used by the evaluation.

    python -m src.modules.red_flag_detection.run_case                  # three built-in demo cases
    python -m src.modules.red_flag_detection.run_case --text "..."     # your own case
    python -m src.modules.red_flag_detection.run_case --no-rag         # LLM alone

It goes through the same agent graph as WhatsApp, with the interview turned off: the dataset has
no patient conversations, so the case text is triaged as it is. To try the interview, use
    python -m src.modules.red_flag_detection.chat
"""

from __future__ import annotations

import argparse
import sys

from src.modules.red_flag_detection import agent
from src.modules.red_flag_detection.types import TriageResult

DEMO_CASES = [
    "58-year-old man. Chest pain spreading to the left arm with heavy sweating for the last 30 minutes. "
    "Heart rate 112, blood pressure 150/95, SpO2 95%.",
    "34-year-old woman. Pain in the lower right abdomen since yesterday, with fever of 38.4 °C and nausea. "
    "Heart rate 98.",
    "22-year-old man. Sore throat and runny nose for two days. Vital signs not recorded.",
]


def run_case(case_text: str, use_rag: bool = True, interview: bool = False, safety: bool = True,
             with_messages: bool = True) -> TriageResult:
    """Triage one case.

    use_rag        retrieve guideline chunks and put them in the prompt
    interview      not supported here: a case text can't answer questions. Use chat.py to try it.
    safety         run apply_safety on the result
    with_messages  also write the patient message and SOAP note. The evaluation sets this to False,
                   because only the ESI level is scored and each message costs another LLM call.
    """
    if interview:
        raise NotImplementedError("run_case has no patient to answer questions. Try the interview with chat.py.")
    state = agent.start(case_text, use_rag=use_rag, max_questions=0, safety=safety, with_messages=with_messages)
    return state["result"]


def print_result(result: TriageResult, case_text: str | None = None) -> None:
    print("=" * 80)
    if case_text:
        print(f"CASE: {case_text}")
    meta = result.meta
    print(f"ESI {result.esi} (before safety: {result.esi_before_safety}, escalated: {result.escalated}) "
          f"| risk {result.risk_score} | {meta.get('latency_s')}s | retrieved {meta.get('n_retrieved')}")
    if "stop_reason" in meta and meta.get("n_questions"):
        print(f"Interview: {meta['n_questions']} questions, stopped because: {meta['stop_reason']}")
    if meta.get("error"):
        print(f"ERROR: {meta['error']}")
    print(f"\nReasoning: {result.rationale}")
    if result.retrieved:
        print("\nRetrieved guideline sections (* = cited):")
        for chunk in result.retrieved:
            mark = "*" if chunk.id in result.citations else " "
            heading = " / ".join(x for x in (chunk.document, chunk.section, chunk.subsection) if x)
            print(f" {mark} [{chunk.id}] {heading}")
    elif result.citations:
        print(f"Citations: {', '.join(result.citations)}")
    if result.patient_message:
        print(f"\nPatient message:\n{result.patient_message}")
    if result.soap:
        print("\nSOAP note:")
        for part, text in result.soap.items():
            print(f"  {part.upper()}: {text}")


def main() -> None:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Triage cases without WhatsApp.")
    parser.add_argument("--text", help="A case description. Without it, three demo cases run.")
    parser.add_argument("--no-rag", action="store_true", help="LLM alone, no retrieval")
    parser.add_argument("--no-safety", action="store_true", help="skip the safety step")
    parser.add_argument("--no-messages", action="store_true", help="skip the patient message and SOAP note")
    args = parser.parse_args()

    for case_text in [args.text] if args.text else DEMO_CASES:
        result = run_case(case_text, use_rag=not args.no_rag, safety=not args.no_safety,
                          with_messages=not args.no_messages)
        print_result(result, case_text)
    print("=" * 80)


if __name__ == "__main__":
    main()
