"""Checks for the numeric-grounding gate. No network, no model.

    python test_factcheck.py
"""
from __future__ import annotations

import sys

from factcheck import check_numbers

FACTS = {"accuracy_pct": 34.0, "accuracy_30d_pct": 17.2, "change_24h_pct": -4.01,
         "change_7d_pct": -4.69, "price": "$47,210", "resolved_calls": 144}

# The first four are sentences the gate wrongly rejected in Dec 2026 - Jan 2027.
PASS = [
    "The model enters today on a 4 call miss streak after its 30-day accuracy dropped to 17.2 percent.",
    "Over the past 30 days, the model has managed just 17.2 percent.",
    "Over the last 30 days, the model's accuracy sits lower at 17.2 percent.",
    "That puts all-time accuracy at 34 percent and 30-day performance at 17.2 percent.",
    "Bitcoin trades at 47,210 dollars after falling 4.01 percent in 24 hours.",
]
REJECT = [
    ("The model is right 30 percent of the time.", "30"),
    ("It has 30 wins on the record.", "30"),
    ("It fell 30 dollars.", "30"),
    ("Over the last 90 days, accuracy was 17.2 percent.", "90"),
    ("Over the last 30 hours, accuracy was 17.2 percent.", "30"),
    ("Its 30-day accuracy is 41.5 percent.", "41.5"),
    ("In the last 30 days it was right 30 percent of the time.", "30"),
]


def problems(sentence: str, facts: dict = FACTS) -> list[str]:
    return check_numbers({"sections": {"s": [sentence]}}, facts)


def main() -> int:
    for s in PASS:
        assert not problems(s), (s, problems(s))
    for s, num in REJECT:
        got = problems(s)
        assert len(got) == 1 and f"The number {num} " in got[0], (s, got)
    # No 30-day figure in the facts, so nothing may be said about 30 days.
    for facts in ({"accuracy_pct": 34.0}, {"accuracy_pct": 34.0, "accuracy_30d_pct": None}):
        assert problems("Over 30 days the model struggled.", facts), facts
    print(f"  {len(PASS)} true sentences pass, {len(REJECT) + 2} invented ones are rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
