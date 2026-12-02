"""
Command-line use:
    python cli.py "As a user I want to log in with email and password..."
    python cli.py --file requirement.txt --csv test_cases.csv
    python cli.py --mode ai --file requirement.txt     (needs ANTHROPIC_API_KEY)
"""

import argparse
import sys

from generator import generate, to_csv, to_markdown


def main():
    p = argparse.ArgumentParser(description="Generate manual test cases from a requirement.")
    p.add_argument("requirement", nargs="?", help="requirement text")
    p.add_argument("--file", help="read the requirement from a text file")
    p.add_argument("--mode", default="auto", choices=["auto", "ai", "rules"])
    p.add_argument("--csv", help="save the test cases to this CSV file (opens in Excel)")
    a = p.parse_args()

    text = open(a.file, encoding="utf-8").read() if a.file else a.requirement
    if not text:
        p.error("give a requirement text or --file")

    cases, used = generate(text, a.mode)
    print(f"Generated {len(cases)} test cases (mode: {used})\n")
    print(to_markdown(cases))
    if a.csv:
        with open(a.csv, "w", encoding="utf-8-sig", newline="") as f:
            f.write(to_csv(cases))
        print(f"\nSaved to {a.csv}")


if __name__ == "__main__":
    sys.exit(main())
