"""PDF rendering with reportlab's SimpleDocTemplate (Platypus).

Returns raw bytes — the caller decides where they go (a Snowflake stage now,
SharePoint later). Keeping this as `render_report(rows) -> bytes` means the
rest of the pipeline never needs to know which engine produced the PDF, so we
could swap reportlab for something else without touching the handler.

This is your canvas. The baseline below produces a valid, decent-looking
report; extend the `story` to make it your own (logo, summary section,
grouping by priority, charts, footer with page numbers, ...).
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Columns: must sum to <= page width minus margins (A4 = 21cm, 2cm each side = 17cm).
_COL_WIDTHS = [2 * cm, 9 * cm, 3 * cm, 2 * cm]


def render_report(rows: list[dict], title: str = "Task Report") -> bytes:
    """Render `rows` into a PDF and return the bytes.

    `rows` is a list of dicts with keys: id, text, priority, done.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        title=title,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
    )
    styles = getSampleStyleSheet()

    story = [
        Paragraph(title, styles["Title"]),
        Spacer(1, 0.5 * cm),
        _build_table(rows, styles),
    ]

    # `build` walks the story, lays out flowables, and paginates automatically.
    doc.build(story)
    return buf.getvalue()


def _build_table(rows: list[dict], styles) -> Table:
    header = ["ID", "Task", "Priority", "Done"]
    body = [
        [
            str(r.get("id", "")),
            # Wrap long text instead of overflowing the cell.
            Paragraph(str(r.get("text", "")), styles["BodyText"]),
            str(r.get("priority", "")),
            "Yes" if r.get("done") else "No",
        ]
        for r in rows
    ]

    table = Table([header] + body, colWidths=_COL_WIDTHS, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                # header row
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                # zebra striping for body rows
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#f1f5f9")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),   # ID column
                ("ALIGN", (3, 0), (3, -1), "CENTER"),   # Done column
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table
