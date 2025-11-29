"""Debug helper to show how extract_deadlines tokenizes and matches patterns.

Run this script with Python and paste the output here if the extractor still returns
an empty table so I can inspect which step is failing.
"""
from agent import extract_deadlines, parse_date_from_phrase

sample = "We have 4 days left to submit the report. Submit project report in 4 days. We also have a meeting on 12/01/2025. Call Alice by Friday to confirm."

print("INPUT:\n", sample)

df = extract_deadlines(sample)
print("\nEXTRACTED DF:\n", df.to_string(index=False))

print("\nRaw parse checks:")
for s in ["4 days", "in 4 days", "4 days left", "by Friday", "12/01/2025"]:
    print(f"\nPhrase: '{s}' -> Parsed: {parse_date_from_phrase(s)}")
