# Report Pipeline

A serverless reporting job for Snowflake. It **reads data from Snowflake**,
**renders a PDF** with reportlab, and writes it to a stage — with SharePoint
upload and AI predictions planned as later steps.

It runs as a **Python stored procedure** (called on demand or by a scheduled
Task). There is no SPCS container and no front-end: the only user is an
app-admin who runs or schedules the job. A Notebook is fine for prototyping,
but the stored procedure is the thing that actually runs.

---

## Table of contents

- [How it works](#how-it-works)
- [Project layout](#project-layout)
- [Prerequisites](#prerequisites)
- [1. Get the code](#1-get-the-code)
- [2. Run it locally (no Snowflake)](#2-run-it-locally-no-snowflake)
- [3. Configure your Snowflake connection](#3-configure-your-snowflake-connection)
- [4. Create the stage](#4-create-the-stage)
- [5. Deploy the procedure](#5-deploy-the-procedure)
- [6. Run the procedure](#6-run-the-procedure)
- [Customizing the report](#customizing-the-report)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)

---

## How it works

```
 ┌──────────────────────── Snowflake account ────────────────────────┐
 │                                                                    │
 │  CALL GENERATE_REPORT(...)         (or a scheduled TASK, later)    │
 │            │                                                       │
 │            ▼                                                       │
 │   ┌──────────────────── stored procedure ───────────────────┐     │
 │   │  data.py   fetch_rows(session)   read rows from a table  │     │
 │   │  pdf.py    render_report(rows)   rows → PDF bytes        │     │
 │   │  handler.py main(...)            put bytes on a stage    │     │
 │   └──────────────────────────────────────────────────────────┘    │
 │            │                                                       │
 │            ▼                                                       │
 │      @REPORT_STAGE/task_report.pdf   (inspect with LIST / GET)     │
 │                                                                    │
 └────────────────────────────────────────────────────────────────────┘
        Local dev renders the same PDF to a file — no Snowflake needed.
```

The whole pipeline is the function `render_report(rows) -> bytes`. Because it
returns bytes, the caller decides where they go — a stage today, SharePoint
later — without the renderer needing to change.

---

## Project layout

```
report-pipeline/
├── README.md
├── requirements.txt
├── snowflake.yml           # Snowflake CLI project (declarative deploy)
├── src/
│   └── reporting/
│       ├── __init__.py
│       ├── pdf.py          # render_report(rows) -> bytes   (the PDF layout)
│       ├── data.py         # fetch_rows(session) -> rows    (the SQL query)
│       └── handler.py      # main(session, stage_path)      (proc entrypoint)
├── scripts/
│   ├── render_local.py     # render sample data -> out/report.pdf  (no Snowflake)
│   └── deploy.py           # register GENERATE_REPORT() in Snowflake (Snowpark alt.)
└── sql/
    └── 01_stage.sql        # CREATE STAGE REPORT_STAGE
```

---

## Prerequisites

- **Python 3.10+** for local development. (The Snowflake runtime uses its own
  Python 3.11 — you don't install anything there; the procedure declares its
  packages and Snowflake provides them.)
- A **Snowflake account** with privileges to create a stage and a procedure in
  some database/schema, and a warehouse to run them.
- The **Snowflake CLI** (`snow`) — used for the deploy in step 5 and to store
  the connection. Install with `pip install snowflake-cli`. (A Python-only
  alternative, `scripts/deploy.py`, is provided if you'd rather not use it.)

---

## 1. Get the code

```bash
cd /Users/ashley/MyProjects/report-pipeline
```

(If this becomes its own git repo: `git init && git add . && git commit -m "v1a scaffold"`.)

---

## 2. Run it locally (no Snowflake)

This renders the PDF from built-in sample data so you can iterate on the layout
without ever connecting to Snowflake. It's the fast loop.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/render_local.py     # writes out/report.pdf
open out/report.pdf                 # macOS; Linux: xdg-open, Windows: start
```

Expected output:

```
wrote 2184 bytes -> out/report.pdf
```

Edit `src/reporting/pdf.py`, re-run, refresh the PDF. Repeat until it looks
right.

---

## 3. Configure your Snowflake connection

`deploy.py` uses a **named connection** from the Snowflake CLI config file at
`~/.snowflake/connections.toml`. Create one entry:

```toml
[my_conn]
account = "your_account_locator"     # e.g. ab12345.us-east-1
user = "YOUR_USER"
authenticator = "externalbrowser"    # SSO popup; or use password / key-pair
role = "YOUR_ROLE"
warehouse = "YOUR_WH"
database = "YOUR_DB"
schema = "YOUR_SCHEMA"
```

> Prefer SSO (`externalbrowser`) or key-pair over a stored password.
> The `database`/`schema` here decide where the stage and procedure live.

You'll pass this connection name to the deploy script via
`SNOWFLAKE_CONNECTION` (defaults to `default`).

---

## 4. Create the stage

Run `sql/01_stage.sql` once, in the database/schema from step 3. Either paste it
into a Snowflake worksheet, or from the CLI:

```bash
snow sql -c my_conn -f sql/01_stage.sql
```

This creates `REPORT_STAGE`, the internal stage where generated PDFs land
(until SharePoint upload is added).

---

## 5. Deploy the procedure

This packages `src/reporting`, uploads it, and creates the
`GENERATE_REPORT(stage_path)` procedure. Use **option A** (Snowflake CLI) by
default; **option B** is a Python-only fallback that does the same thing.

### Option A — Snowflake CLI (declarative, recommended)

Driven by `snowflake.yml`. `build` resolves dependencies from `requirements.txt`
(reportlab comes from Snowflake's Anaconda channel; `snowflake-snowpark-python`
is provided by the runtime) and zips the package; `deploy` creates the procedure.

```bash
snow snowpark build
snow snowpark deploy --connection my_conn
```

> The `snowflake.yml` here targets the current CLI schema
> (`definition_version: 2`). If your installed `snow` version rejects it,
> generate a fresh template with `snow snowpark init tmp` and reconcile the
> differences — the moving parts are the `handler`, `artifacts` mapping, and
> `runtime`.

### Option B — Snowpark script (no CLI)

```bash
SNOWFLAKE_CONNECTION=my_conn python scripts/deploy.py
# -> registered GENERATE_REPORT(stage_path)
```

`deploy.py` uses Snowpark's `sproc.register`, which packages `src/reporting` and
declares the runtime packages itself. Pick this if you don't want the CLI.

---

## 6. Run the procedure

In a worksheet or via `snow sql`:

```sql
CALL GENERATE_REPORT('@REPORT_STAGE/task_report.pdf');
-- -> "wrote N bytes to @REPORT_STAGE/task_report.pdf"

LIST @REPORT_STAGE;                              -- confirm the file is there
GET @REPORT_STAGE/task_report.pdf file:///tmp/;  -- download it to inspect
```

That's v1a end to end: data → PDF → stage.

---

## Customizing the report

Two files are meant to be edited:

1. **`src/reporting/data.py` → `fetch_rows()`** — the SQL query. It currently
   selects `id, text, priority, done` from a `tasks` table; point it at your
   real table or view. Keep the selected column names matching what the
   renderer reads, or adjust the renderer to match.

2. **`src/reporting/pdf.py` → `render_report()`** — the layout. The baseline is
   a title plus a zebra-striped table; extend the `story` list to add a summary
   section, grouping, a logo, page-number footers, etc. Iterate using
   `scripts/render_local.py`.

---

## Troubleshooting

| Symptom | Fix |
|--------|-----|
| `ModuleNotFoundError: reportlab` (local) | Activate the venv and `pip install -r requirements.txt`. |
| `ModuleNotFoundError: reporting` (local scripts) | Run from the project root; the scripts add `src/` to the path. |
| `deploy.py` can't connect | Check the connection name and that `~/.snowflake/connections.toml` has that entry. Test with `snow sql -c my_conn -q "select 1"`. |
| `CALL` fails with a packages error | The role/account must allow the Snowflake Anaconda packages; `reportlab` is in the channel. Re-run `deploy.py` so packages are declared. |
| `LIST @REPORT_STAGE` is empty | The `CALL` returned an error, or wrote to a different path. Re-run the `CALL` and read its returned string. |
| PDF text overflows the cell | Long text is wrapped via `Paragraph`; widen the column in `_COL_WIDTHS` or shorten content. |

---

## Roadmap

| Step | What | State |
|------|------|-------|
| **v1a** | read rows → `SimpleDocTemplate` PDF → write to a stage | **done (this scaffold)** |
| v1b | upload the PDF to SharePoint (Graph API + External Access Integration + `SECRET`) | next |
| v1c | wrap in a Task for scheduled, unattended runs | later |
| v2  | insert a Cortex prediction step before rendering | later |
| v3  | swap/extend prediction to AI Foundry (Azure OpenAI) over the same egress | later |
