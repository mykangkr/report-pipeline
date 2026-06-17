"""Stored-procedure entry point: read -> render -> write to a stage.

This is the function Snowflake calls. It does no rendering or SQL itself —
it just wires the two together and puts the bytes on a stage. SharePoint
upload replaces (or follows) the stage write in a later step.

Local note: don't run this directly; use scripts/render_local.py to iterate
on the PDF without a Snowflake connection.
"""

import io

from .data import fetch_rows
from .pdf import render_report


def main(session, stage_path: str = "@REPORT_STAGE/task_report.pdf") -> str:
    """Generate the report and upload it to an internal stage.

    `stage_path` is a full stage path including the file name.
    Returns a short status string (what a CALL will show).
    """
    rows = fetch_rows(session)
    pdf_bytes = render_report(rows)

    # put_stream uploads an in-memory stream straight to the stage — no local
    # filesystem needed, which matters inside the proc sandbox.
    session.file.put_stream(
        io.BytesIO(pdf_bytes),
        stage_path,
        auto_compress=False,   # keep it a .pdf, not a .pdf.gz
        overwrite=True,
    )
    return f"wrote {len(pdf_bytes)} bytes to {stage_path}"
