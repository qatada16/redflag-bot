"""Show the cases the WhatsApp bot saved in case_records/: the doctor's side of each conversation.

    python -m src.modules.whatsapp.cases            # list every case, newest first
    python -m src.modules.whatsapp.cases --last     # the full record of the newest case
    python -m src.modules.whatsapp.cases WA_1a2b3c4d_1764000000
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.modules.whatsapp.conversation import CASE_DIR


def load_cases(folder: Path = CASE_DIR) -> list[dict]:
    records = [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("WA_*.json")]
    return sorted(records, key=lambda r: r["case_id"].rsplit("_", 1)[-1], reverse=True)


def print_case(record: dict) -> None:
    print("=" * 80)
    print(f"{record['case_id']}  {record['timestamp']}")
    print(f"ESI {record['esi']} ({record['level']}) | before safety: {record['esi_before_safety']} | "
          f"escalated: {record['escalated']} | risk {record['risk_score']}")
    meta = record.get("meta", {})
    print(f"Interview: {meta.get('n_questions', 0)} questions, stopped because: {meta.get('stop_reason')}")
    if meta.get("error"):
        print(f"ERROR: {meta['error']}")

    print(f"\nPatient: {record['first_message']}")
    for turn in record["turns"]:
        print(f"Bot: {turn['question']}")
        print(f"Patient: {turn['answer']}")
    print(f"Bot: {record['patient_message']}")

    print(f"\nReasoning: {record['rationale']}")
    if record["retrieved"]:
        cited = set(record["citations"])
        print("Retrieved: " + ", ".join(f"{c}*" if c in cited else c for c in record["retrieved"])
              + "   (* = cited)")
    print("\nSOAP note:")
    for part, text in record["soap"].items():
        print(f"  {part.upper()}: {text}")


def main() -> None:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Show saved WhatsApp cases.")
    parser.add_argument("case_id", nargs="?", help="show this case in full")
    parser.add_argument("--last", action="store_true", help="show the newest case in full")
    args = parser.parse_args()

    records = load_cases()
    if not records:
        print(f"No cases in {CASE_DIR}/ yet.")
        return
    if args.case_id or args.last:
        match = records[0] if args.last else next((r for r in records if r["case_id"] == args.case_id), None)
        if match is None:
            print(f"No case called {args.case_id}.")
            return
        print_case(match)
        print("=" * 80)
        return

    for r in records:
        first = r["first_message"] if len(r["first_message"]) <= 50 else r["first_message"][:47] + "..."
        print(f"{r['case_id']}  {r['timestamp']}  ESI {r['esi']}  {first}")


if __name__ == "__main__":
    main()
