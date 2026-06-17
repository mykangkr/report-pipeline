"""Render the report locally with sample data — no Snowflake needed.

    python scripts/render_local.py

Writes out/report.pdf so you can iterate on the layout fast. This is the
loop you'll live in while making the PDF your own: edit src/reporting/pdf.py,
re-run, open the PDF.
"""

import os
import sys

# Make `import reporting` work when run from the repo root.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from reporting.pdf import render_report  # noqa: E402

SAMPLE = [
    {"id": "1", "text": "Draft the architecture decision doc", "priority": "high", "done": True},
    {"id": "2", "text": "Scaffold the reporting project", "priority": "high", "done": False},
    {"id": "3", "text": "Write the real task query in data.py", "priority": "medium", "done": False},
    {"id": "4", "text": "Make the PDF layout your own in pdf.py", "priority": "low", "done": False},
]


def run() -> None:
    pdf = render_report(SAMPLE)
    os.makedirs("out", exist_ok=True)
    path = os.path.join("out", "report.pdf")
    with open(path, "wb") as f:
        f.write(pdf)
    print(f"wrote {len(pdf)} bytes -> {path}")


if __name__ == "__main__":
    run()
