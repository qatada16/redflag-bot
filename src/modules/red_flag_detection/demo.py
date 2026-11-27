"""Scripted demo conversations: the same agent as WhatsApp, with the patient's replies written in advance.

    python -m src.modules.red_flag_detection.demo              # all three cases
    python -m src.modules.red_flag_detection.demo --case 1     # only the critical one
    python -m src.modules.red_flag_detection.demo --no-rag

The agent decides its own questions, so they won't match the script word for word. The patient's
replies are given in order and say a little more each time; when the script runs out, the patient
answers "I don't know". Use it to rehearse, and to check the whole flow with a real API key.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import sys

from src.modules.red_flag_detection import agent
from src.modules.red_flag_detection.run_case import print_result

DEMO_SCRIPTS = [
    {
        "title": "Critical: chest pain spreading to the arm",
        "first": "My father has chest pain since 30 minutes",
        "replies": [
            "It goes to his left arm and he is sweating a lot",
            "He is 58",
            "Yes, he feels short of breath",
            "He has high blood pressure",
        ],
    },
    {
        "title": "Mid-acuity: abdominal pain with fever",
        "first": "I have pain in my stomach on the right side since yesterday",
        "replies": [
            "I am 34, female",
            "It is getting worse slowly, about 6 out of 10",
            "Yes I have fever, my thermometer says 38.4",
            "I vomited once. I am not pregnant",
            "No blood",
        ],
    },
    {
        "title": "Low-acuity: sore throat",
        "first": "Sore throat and runny nose for two days",
        "replies": [
            "I am 22, male",
            "No trouble breathing or swallowing",
            "No fever",
            "I can eat and drink normally",
        ],
    },
]


def run_script(script: dict, use_rag: bool = True, max_questions: int = agent.MAX_QUESTIONS,
               verbose: bool = False) -> dict:
    quiet = contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())
    print(f"\n### {script['title']}")
    print(f"Patient: {script['first']}")
    replies = list(script["replies"])
    with quiet:
        state = agent.start(script["first"], use_rag=use_rag, max_questions=max_questions)
    while not state.get("done"):
        print(f"Bot: {agent.reply_text(state)}")
        reply = replies.pop(0) if replies else "I don't know"
        print(f"Patient: {reply}")
        with quiet:
            state = agent.answer(state, reply)
    print(f"Bot: {agent.reply_text(state)}")
    print("\n--- What the doctor sees " + "-" * 55)
    print_result(state["result"])
    return state


def main() -> None:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Play the scripted demo conversations.")
    parser.add_argument("--case", type=int, choices=range(1, len(DEMO_SCRIPTS) + 1),
                        help="play only this case (1 critical, 2 mid, 3 low)")
    parser.add_argument("--no-rag", action="store_true", help="LLM alone, no retrieval")
    parser.add_argument("--max-questions", type=int, default=agent.MAX_QUESTIONS)
    parser.add_argument("--verbose", action="store_true", help="show LLM and debug output")
    args = parser.parse_args()

    scripts = [DEMO_SCRIPTS[args.case - 1]] if args.case else DEMO_SCRIPTS
    for script in scripts:
        run_script(script, use_rag=not args.no_rag, max_questions=args.max_questions, verbose=args.verbose)
    print("=" * 80)


if __name__ == "__main__":
    main()
