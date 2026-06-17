"""Read report data from Snowflake.

`fetch_rows` runs inside the stored procedure with a live Snowpark Session.
Writing the real query is your job (one of the two "interesting parts").

Snowpark returns column names UPPERCASE; we lower-case the keys here so the
renderer can use friendly names like `r["text"]` regardless of the source.
"""


def fetch_rows(session) -> list[dict]:
    """Return report rows as dicts with keys: id, text, priority, done.

    TODO(you): replace the query with the real one for your table/view.
    Keep the SELECTed column names matching the keys `render_report` expects
    (id, text, priority, done), or adjust the renderer to match.
    """
    rows = session.sql(
        """
        SELECT id, text, priority, done
        FROM tasks
        ORDER BY priority
        """
    ).collect()

    return [_normalize(row.as_dict()) for row in rows]


def _normalize(d: dict) -> dict:
    return {k.lower(): v for k, v in d.items()}
