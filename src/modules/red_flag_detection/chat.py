"""Talk to the triage agent in the terminal: the same agent as WhatsApp, without WhatsApp.

    python -m src.modules.red_flag_detection.chat
    python -m src.modules.red_flag_detection.chat --no-rag --max-questions 3
    python -m src.modules.red_flag_detection.chat --verbose      # show LLM and debug output

Type as the patient. Commands: "reset" starts over, "quit" exits.
Use it to try the interview, and as the demo fallback if WhatsApp is down.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import sys

from src.modules.red_flag_detection import agent
from src.modules.red_flag_detection.run_case import print_result


def _quiet(verbose: bool):
    """Hide the debug prints from the LLM and message modules unless --verbose is on."""
    return contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())


def chat_once(args) -> bool:
    """One conversation. Returns False when the user wants to quit."""
    print("\nDescribe the problem (or 'quit'):")
    first = input("Patient: ").strip()
    if first.lower() in ("quit", "exit"):
        return False
    if not first or first.lower() == "reset":
        return True

    with _quiet(args.verbose):
        state = agent.start(first, use_rag=not args.no_rag, max_questions=args.max_questions)
    while not state.get("done"):
        print(f"Bot: {agent.reply_text(state)}")
        reply = input("Patient: ").strip()
        if reply.lower() in ("quit", "exit"):
            return False
        if reply.lower() == "reset":
            return True
        with _quiet(args.verbose):
            state = agent.answer(state, reply)

    print(f"Bot: {agent.reply_text(state)}")
    print("\n--- What the doctor sees " + "-" * 55)
    print_result(state["result"])
    print("=" * 80)
    return True


def main() -> None:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chat with the triage agent in the terminal.")
    parser.add_argument("--no-rag", action="store_true", help="LLM alone, no retrieval")
    parser.add_argument("--max-questions", type=int, default=agent.MAX_QUESTIONS)
    parser.add_argument("--verbose", action="store_true", help="show LLM and debug output")
    args = parser.parse_args()

    print("RedFlag triage agent (terminal). Commands: 'reset', 'quit'.")
    try:
        while chat_once(args):
            pass
    except (KeyboardInterrupt, EOFError):
        print()


if __name__ == "__main__":
    main()
