"""Helper for the script writer. Claude Code writes the words; this keeps it honest.

    python script_writer.py ideas                     # top outliers and past results
    python script_writer.py check scripts/name.md     # is the script ready to film?
    python script_writer.py log scripts/name.md 1500  # record the views it got
"""

import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "output" / "live" / "results.json"
LOG = ROOT / "performance.csv"

HOOK_COUNT = 3
HOOK_MAX_WORDS = 12
SCRIPT_WORDS = (60, 150)
BANNED = ["game changer", "game-changer", "insane", "mind blowing", "mind-blowing",
          "in today's video", "unlock", "delve"]


def section(text, heading):
    match = re.search(rf"^## {heading}[ \t]*\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else ""


def hooks_of(text):
    return re.findall(r"^\d+\.\s+(.+)$", section(text, "Hooks"), re.MULTILINE)


def check(text):
    """Returns a list of problems. An empty list means the script passes."""
    problems = []
    hooks = hooks_of(text)
    if len(hooks) != HOOK_COUNT:
        problems.append(f"Needs {HOOK_COUNT} numbered hooks, found {len(hooks)}.")
    for number, hook in enumerate(hooks, 1):
        if len(hook.split()) > HOOK_MAX_WORDS:
            problems.append(f"Hook {number} is over {HOOK_MAX_WORDS} words.")
    body = section(text, "Script")
    words = len(body.split())
    low, high = SCRIPT_WORDS
    if not low <= words <= high:
        problems.append(f"Script is {words} words; aim for {low} to {high}.")
    spoken = " ".join(hooks + [body]).lower().replace("\u2019", "'")
    for phrase in BANNED:
        if re.search(rf"\b{re.escape(phrase)}\b", spoken):
            problems.append(f'Uses the overworked phrase "{phrase}".')
    unchecked = text.count("[CHECK")
    if unchecked:
        problems.append(f"{unchecked} claim(s) still marked [CHECK]. Verify each one, then remove the mark.")
    return problems


def read_log():
    if not LOG.exists():
        return []
    with LOG.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def add_result(script, views):
    hooks = hooks_of(script.read_text(encoding="utf-8-sig"))
    is_new = not LOG.exists()
    with LOG.open("a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        if is_new:
            writer.writerow(["date", "script", "first_hook", "views"])
        writer.writerow([date.today().isoformat(), script.name, hooks[0] if hooks else "", views])


def ideas():
    if not RESULTS.exists():
        print("No tracker results yet. Run: python tracker.py")
        return
    result = json.loads(RESULTS.read_text(encoding="utf-8"))
    print(f"Outliers from {result['data_from'][:10]}:")
    for video in result["videos"][:5]:
        print(f"  {video['score']}x | {video['id']} | {video['channel']} | {video['title']}")
    rows = sorted(read_log(), key=lambda row: int(row["views"]), reverse=True)
    print("\nYour past results, best first:" if rows else "\nNo past results logged yet.")
    for row in rows[:10]:
        print(f"  {row['views']} views | {row['first_hook']}")


def main(args):
    if args == ["ideas"]:
        ideas()
    elif len(args) == 2 and args[0] == "check":
        problems = check(Path(args[1]).read_text(encoding="utf-8-sig"))
        print("READY: passes every check." if not problems else "NOT READY:")
        for problem in problems:
            print(f"  - {problem}")
        return 1 if problems else 0
    elif len(args) == 3 and args[0] == "log" and args[2].isdigit():
        add_result(Path(args[1]), int(args[2]))
        print("Saved to performance.csv.")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
