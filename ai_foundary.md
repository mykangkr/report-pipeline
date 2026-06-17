# Azure AI Foundry — Learning Notes

A working guide for building the prediction step of our pipeline:
**Snowflake (data) → AI Foundry (predict with gpt-4o, instead of Snowflake Cortex) → report → SharePoint (integration TBD).**

These notes assume: we already have a **deployed gpt-4o model**, its **endpoint**
(`https://<something>.openai.azure.com/...`, Azure OpenAI style), and a **key** from the team.

---

## 1. Mental model — stop the menus from confusing you

The portal's menus collapse several real things into one screen. The actual hierarchy:

```
Hub                     ← team-level boundary. Shared storage, key vault, connections, security.
 └─ Project             ← a workspace. Prompt flow lives HERE. (You build inside one.)
     ├─ Deployments     ← the MODEL + ENDPOINT live here   ← we already have this
     ├─ Connections     ← managed links to models/data (store the key, not in code)
     ├─ Prompt flow     ← orchestration tool (what we're using)
     └─ Agents          ← a DIFFERENT, optional thing — NOT needed for us
```

Key clarifications that removed the early confusion:

- **The "global name assigned to the team" is the Hub**, not the Project. That instinct was right, just one level too low.
- **A Project is like a VS Code project** — a self-contained workspace — but heavier: it's a cloud resource with its own identity, access control, connections, and cost tracking. Not just a folder.
- **Prompt flows live inside exactly one Project.** One project can hold many flows / many apps. You only spin up a *new* project for a genuinely separate product. For this pipeline: **one project, add more flows as it grows.**
- **Empty tabs (Agents, Experiments, …) are normal** — a Project is a container of features you fill in over time. Their emptiness confirms a Project is a workspace, not a team label.

### Prompt flow vs Agents (why the senior mentioned only Prompt flow)

| | What it is | Us? |
|---|---|---|
| **Prompt flow** | A deterministic pipeline: input → prompt (+ optional Python) → structured output. Testable, versionable, deployable. | ✅ Exactly our use case |
| **Agents** | An autonomous assistant that decides which tools to call in a loop. | ❌ Not needed |

---

## 2. Why bother with Prompt flow instead of just a script?

We already have working Python that calls gpt-4o. Prompt flow is worth it because it adds:

- **Batch runs** over a dataset (e.g. thousands of Snowflake rows) in one go.
- **Evaluation** — measure prediction quality against known-correct answers.
- **Deployment** as a managed endpoint.
- **Secrets out of code** — the key lives in a managed **Connection**, not the source.
- **Team visibility + versioning** — reviewable by others.

If we only ever needed a one-off script, Prompt flow would be overkill. For a *team capability*, it's the right tool. (Its core value is the **development loop** — building, batch-testing, evaluating the prompt — independent of whether we later deploy it.)

---

## 3. The one genuinely new concept: Connections

In a local script you pass the key directly. In Prompt flow you **never** put the key in the
flow. You create an **Azure OpenAI Connection** once (endpoint + key), name it (e.g. `my_aoai_conn`),
and the LLM node references it by name. This is why a flow is safe to commit and share.

The standalone Connections list now lives in the **Management center** (project settings), but you
don't need it if the connection already **shows up selectable in the LLM node** — that means the
team already created it at the Hub level.

---

## 4. Anatomy of a flow — our script, rearranged

A flow is a small graph defined by `flow.dag.yaml`. Mapping from a local script:

| Local script | Prompt flow |
|---|---|
| `AzureOpenAI(api_key=...)` client | A **Connection** (endpoint + key) |
| Prompt string | A `.jinja2` prompt template |
| Input variable | Flow **`inputs`** |
| `print(answer)` / return | Flow **`outputs`** |
| Result parsing | Optional **Python node** |

Minimal flow for our case:

```yaml
# flow.dag.yaml
inputs:
  record:                      # one row/field from Snowflake
    type: string
outputs:
  prediction:
    type: string
    reference: ${predict.output}
nodes:
- name: predict
  type: llm
  source:
    type: code
    path: predict.jinja2
  inputs:
    deployment_name: gpt-4o
    temperature: 0             # predictions → deterministic
    record: ${inputs.record}
  connection: my_aoai_conn     # ← key lives here, not in code
  api: chat
```

```jinja2
{# predict.jinja2 — just the prompt #}
system:
You classify records. Respond with only the label.
user:
{{record}}
```

---

## 5. Do we need a local Python project? — No.

This was a recurring point of confusion. Separate the two meanings of "Python":

- **Prompt flow itself runs entirely in the cloud portal.** Build, data file, batch run, evaluation,
  even deploy — all in the browser on Azure compute. **No local Python project required.**
  (A code-first `promptflow` SDK + VS Code path exists, but it's an optional later optimization. Ignore for now.)
- **Glue code around the prediction step** (export Snowflake → file; later move report → SharePoint)
  is Python that runs *somewhere*, but it is **not** a Prompt flow project — just helper scripts.
  For learning, you don't even need it yet (use hardcoded data).

```
┌──────────── runs in the CLOUD (portal, no local setup) ────────────┐
│  Prompt flow: build → data file → batch run → evaluate → deploy    │
└────────────────────────────────────────────────────────────────────┘
      ▲ feed a file                              │ predictions
   [export Snowflake → jsonl]            [move report → SharePoint]
      └──── "glue code" — Python, but NOT a Prompt flow project ──────┘
```

---

## 6. Batch run — the bridge to Snowflake

A single run uses **one** value you type in. A **batch run** runs the same flow over **many** rows
from a **dataset file** (`.jsonl` / `.csv`) — one execution per row, all results in a table.

There is **no inline "type many rows" mode** — batch always reads a file. But "hardcoded" values are
just a file you wrote by hand:

```jsonl
{"record": "first example row of text"}
{"record": "second example row"}
{"record": "third example row"}
```

Save those lines as `data.jsonl` in any text editor (no code needed) and upload them.

**Finding the batch run (labels drift between versions):**
- Under the **Run** button's dropdown (▾), as *Run* vs *Batch run*.
- Under an **Evaluate** / **Custom evaluation** button — batch + evaluation are merged here.
  You can **skip** setting up ground-truth/prediction metrics and still get the predictions table.
- A toggle in the **Inputs** section to switch the source from a typed value to a dataset.
- Make sure the **compute session / runtime** is active first.

Mapping: set the flow input to `${data.record}` (fill input `record` from the `record` column).

To use real data later: a ~15-line script runs a Snowflake query and writes each row as a JSON line;
that file becomes the dataset. Optional until learning is done.

---

## 7. Deployment — and an honest caveat

Deploying the flow as an **online endpoint** is the documented way to call it from Python / Snowflake /
elsewhere. The request/response contract is just the flow's I/O schema over HTTP: body `{"record": ...}`,
response `{"prediction": ...}`.

**Caveat for our use case:** an online endpoint is a **real-time service** — it runs a VM **24/7** and
bills even when idle. Our pipeline is **batch + scheduled** (predict a batch, build a report, occasionally).
Three patterns:

| Pattern | What it is | Fit |
|---|---|---|
| **Deploy flow as online endpoint** | 24/7 REST service, per-row | ⚠️ Works, but pays for idle compute |
| **Run flow as a batch job** | Trigger batch programmatically on a schedule | ✅ Closer to the need |
| **Call gpt-4o directly from a scheduled script** | Skip deploying; reuse existing Python | ✅ Simplest; we already have the code |

Since our "prediction" is just **gpt-4o + a prompt**, we may not need a live endpoint **at all** for
production. **Decision deferred to the team** (ties into the orchestration/SharePoint architecture).

If deploying just to learn: pick the **smallest VM**, **key-based** auth, and **delete the endpoint
afterward** — it bills around the clock otherwise. Get the scoring **URL + key** from the **Consume** tab.

---

## 8. Reference: calling a deployed endpoint

> Illustrative only — not wired to a live endpoint. Both get URL + key from the **Consume** tab.
> Note the body/response mirror the flow's `inputs`/`outputs` exactly.

### Python client

```python
import os
import requests

ENDPOINT_URL = os.environ["FLOW_ENDPOINT_URL"]   # e.g. https://<name>.<region>.inference.ml.azure.com/score
ENDPOINT_KEY = os.environ["FLOW_ENDPOINT_KEY"]

def predict(record: str) -> str:
    resp = requests.post(
        ENDPOINT_URL,
        headers={
            "Authorization": f"Bearer {ENDPOINT_KEY}",
            "Content-Type": "application/json",
            # "azureml-model-deployment": "blue",  # optional: target a named deployment
        },
        json={"record": record},        # ← flow INPUT schema
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["prediction"]    # ← flow OUTPUT schema

if __name__ == "__main__":
    for row in ["first example row", "second example row"]:
        print(row, "->", predict(row))
```

### Snowflake SQL version

Plain SQL can't make HTTP calls — Snowflake reaches an endpoint via **External Network Access**
(network rule + secret + integration) and a small **Python UDF** that does the POST.

```sql
-- 1. Allow egress to the endpoint host
CREATE OR REPLACE NETWORK RULE aoai_flow_rule
  MODE = EGRESS  TYPE = HOST_PORT
  VALUE_LIST = ('your-endpoint.region.inference.ml.azure.com');   -- host only, no https://

-- 2. Store the endpoint key as a secret
CREATE OR REPLACE SECRET aoai_flow_key
  TYPE = GENERIC_STRING  SECRET_STRING = 'PASTE_ENDPOINT_KEY';

-- 3. Bundle rule + secret into an integration
CREATE OR REPLACE EXTERNAL ACCESS INTEGRATION aoai_flow_integration
  ALLOWED_NETWORK_RULES = (aoai_flow_rule)
  ALLOWED_AUTHENTICATION_SECRETS = (aoai_flow_key)
  ENABLED = TRUE;

-- 4. Python UDF that calls the flow endpoint
CREATE OR REPLACE FUNCTION predict_with_flow(record STRING)
  RETURNS STRING
  LANGUAGE PYTHON  RUNTIME_VERSION = 3.11  HANDLER = 'call'
  EXTERNAL_ACCESS_INTEGRATIONS = (aoai_flow_integration)
  SECRETS = ('key' = aoai_flow_key)
  PACKAGES = ('requests')
AS
$$
import _snowflake, requests
ENDPOINT_URL = 'https://your-endpoint.region.inference.ml.azure.com/score'
def call(record):
    key = _snowflake.get_generic_secret_string('key')
    r = requests.post(
        ENDPOINT_URL,
        headers={'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'},
        json={'record': record}, timeout=60,
    )
    r.raise_for_status()
    return r.json().get('prediction')
$$;

-- 5. Predict straight over a table, in SQL
SELECT id, text_col, predict_with_flow(text_col) AS prediction
FROM   my_table
LIMIT  100;
```

**The two patterns vs the pending team decision:**

| | Where prediction runs | Good when |
|---|---|---|
| **Python client** | External job (laptop / Function / scheduled script) | Orchestration lives outside Snowflake |
| **Snowflake UDF** | Inside Snowflake, row-by-row in SQL | Data + report stay in Snowflake |

The Snowflake UDF is structurally the same shape as Cortex (`SELECT fn(col) FROM table`) but points at
**our** gpt-4o instead of Cortex — a near drop-in replacement, data never leaves Snowflake. Strong
candidate, but depends on the orchestration/integration decision.

---

## 9. Must-know / gotchas (the things tutorials skip)

Ordered by relevance to a **batch reporting** pipeline. The three you can't skip:
**(1) rate limits + backoff, (2) structured/JSON output, (3) cost of idle compute.**

### 💸 Money & limits (the surprises)

- **Two things cost money, not one** — model **tokens** *and* **compute**. A deployed endpoint's VM
  runs 24/7; even the authoring **runtime/compute session** bills while on. Idle compute, not tokens,
  is what causes surprise bills. → Delete unused endpoints; let runtime sessions auto-shut-down.
- **Rate limits (TPM / RPM) will stop your batch.** The deployment has tokens- and requests-per-minute
  quotas; a batch over thousands of rows *will* hit HTTP **429** partway. → Add **retry with backoff**;
  check quota before sizing a batch. The #1 thing that breaks a working flow when it scales.
- **Cheaper batch path:** Azure OpenAI has a **Batch deployment type** — ~**50% cheaper**, async, up to
  24h turnaround. Often the ideal fit for a *report* (not real-time). Investigate before a live endpoint.

### 🎯 Making the output trustworthy

- **Get structured output, not prose.** Use **JSON mode / `response_format` / tool (function) calling**
  so the model returns clean JSON every run. Essential for feeding a report. (Our flow currently returns
  a free-text string — fine for learning, fragile for a pipeline.)
- **`temperature=0` is not fully deterministic.** Same input can still vary; `seed` helps but doesn't
  guarantee. Don't assume identical reruns — matters when someone asks why a number changed.
- **Evaluation isn't optional for a report.** Without scoring vs known-correct answers, you don't know the
  predictions are right — and a report implies people trust the numbers.
- **Content filters can silently block/alter output.** On by default; sensitive data may trip it. Severity
  is configurable (with approval).

### 🏢 Enterprise reality (governance)

- **Know what data leaves Snowflake and where.** Microsoft does **not** train on your data, but
  prompts/completions can be **logged up to 30 days for abuse monitoring** (exemptible with approval).
  Confirm **region/data residency** and logging posture for sensitive report data.
- **Prefer Entra ID (managed identity) over raw keys.** Keys work but are a liability. Our **"subscription
  key"** wording hints the model may be fronted by **APIM** — confirm, since it changes auth and access control.
- **Models get retired.** gpt-4o has **dated versions** with retirement dates; a pinned old version can stop
  working, auto-update can change behavior silently. Know your version and watch the deprecation schedule.
- **Prompt injection** — if Snowflake text is user-generated, it can contain instructions that hijack the
  prompt. Treat row data as untrusted; keep instructions and data clearly separated.

---

## 10. Progress & roadmap

```
[done]  single run (one typed input)
[done]  built the flow (LLM node + connection + prompt)
[done]  batch run over an uploaded file (via Custom evaluation, metrics skipped)
[paused] deploy as endpoint — waiting on team architecture decision
[todo]  structured/JSON output — switch the flow from free text to parseable JSON (response_format / tool calling)
[todo]  evaluation — needs ~20+ rows with known-correct answers; turns "it runs" into "we trust it"
[todo]  rate-limit handling — retry/backoff before any large batch
[todo]  investigate Batch deployment type (~50% cheaper, async) for the report job
[todo]  pick the production pattern (endpoint vs scheduled batch vs direct script)
[todo]  Snowflake → predict → report → SharePoint wiring (waits on integration decision)
```

## 11. Open decisions (owned by the team)

- **Operationalization:** live endpoint vs scheduled batch vs direct gpt-4o script.
- **SharePoint integration:** still being decided — not in scope yet.
- **Where orchestration runs:** inside Snowflake (UDF) vs external Python — couples to the above.
