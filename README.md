# BRAVO Executive PowerPoint Engine

A standalone, locally run service that turns one validated JSON report into an editable,
executive-quality PowerPoint deck (`.pptx`) for the BRAVO employee-recognition programme.

It produces two nine-slide decks from the same design system:

| Audience | Scope | Scorecard rows |
|---|---|---|
| `cxo` | Company-wide | Domains |
| `domain_head` | One authorised domain | Businesses or units in that domain |

## What it does, and what it deliberately does not do

**It does:**
- validate a versioned JSON payload (`schema_version` 1.x) and return errors tied to specific fields
- plan the slides and build native, editable PowerPoint charts, tables and shapes, with no images or screenshots
- put mandatory methodology caveats on the slides themselves (approximate headcount, keyword-based value mapping, partial periods, culture index)
- show `null` as "—" or "Not available", never as zero
- render only narrative statements whose evidence IDs match a supplied metric definition

**It does not:**
- connect to the BRAVO database, call BRAVO APIs or read raw award or employee data
- calculate or recalculate any KPI (all values come from the BRAVO backend)
- invent targets, benchmarks, rankings, causes or recommendations
- use green/amber/red for performance (only for BRAVO's own upload-status categories)
- show employee names
- call any external service (no LLM, slide API, analytics or cloud storage)

## Folder separation

The engine is a **sibling** of the web application. It is not inside it:

```
D:\
├── BRAVO web app\          ← existing web app (bravo-backend\, bravo_frontend\) — untouched
└── bravo-ppt-engine\       ← this project
```

It has its own virtual environment, dependencies, configuration, tests and Dockerfile. Nothing in
the web app references it, and it references nothing in the web app.

## Project layout

```
app/
  main.py                 FastAPI app factory (size limit, auth, OpenAPI)
  cli.py                  validate / generate from the command line
  api/                    routes.py, security.py (API key, body-size limit)
  core/                   config.py (ENGINE_* settings), errors.py
  schemas/                request.py (Pydantic contract), response.py
  services/               validation.py (business rules), file_output.py (temp files)
  planning/               planner.py, cxo_profile.py, domain_head_profile.py, titles.py
  presentation/           theme.py, helpers.py, charts.py, tables.py, formatting.py, caveats.py,
                          generator.py, slides/ (one module per slide type)
schemas/bravo_presentation.schema.json   generated from the Pydantic models
examples/                 cxo_sample.json, domain_head_sample.json (synthetic)
tests/                    pytest suite
tools/                    export_schema.py, render_with_powerpoint.py (dev-only QA)
output/                   local CLI output (git-ignored)
```

## Setup

You need Python 3.11 or later (tested with 3.13 on Windows).

```powershell
cd D:\bravo-ppt-engine
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt    # runtime only: pip install -r requirements.txt
copy .env.example .env                 # optional: edit settings
```

## Run the API locally

```powershell
python -m app                          # binds 127.0.0.1:8085 by default
# or: uvicorn app.main:app --host 127.0.0.1 --port 8085
```

In development mode, Swagger docs are at <http://127.0.0.1:8085/docs>. They are disabled by
default in production.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness check (no auth) |
| `GET /api/v1/capabilities` | Supported schema version, audiences, themes and slide profiles |
| `POST /api/v1/presentations/validate` | Validate without generating: `200` if valid, `422` with field errors otherwise |
| `POST /api/v1/presentations/generate` | Validate and return the `.pptx` as a file download (`422` if invalid) |

Example calls (PowerShell):

```powershell
# Validate
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8085/api/v1/presentations/validate `
  -ContentType application/json -InFile examples\cxo_sample.json

# Generate both synthetic decks
Invoke-WebRequest -Method Post -Uri http://127.0.0.1:8085/api/v1/presentations/generate `
  -ContentType application/json -InFile examples\cxo_sample.json -OutFile output\cxo.pptx
Invoke-WebRequest -Method Post -Uri http://127.0.0.1:8085/api/v1/presentations/generate `
  -ContentType application/json -InFile examples\domain_head_sample.json -OutFile output\domain_head.pptx
```

With curl: `curl -X POST -H "Content-Type: application/json" -H "X-Engine-API-Key: <key>" --data-binary @examples/cxo_sample.json http://127.0.0.1:8085/api/v1/presentations/generate -o cxo.pptx`

## Use without a server (CLI)

```powershell
python -m app.cli validate examples\cxo_sample.json
python -m app.cli generate examples\cxo_sample.json        -o output\bravo_cxo_sample.pptx
python -m app.cli generate examples\domain_head_sample.json -o output\bravo_domain_head_sample.pptx
```

## Tests

```powershell
python -m pytest                       # whole suite; no database, no network, synthetic data only
python tools\export_schema.py --check  # JSON Schema in sync with the Pydantic models
```

The suite covers contract validation (versions, financial-quarter dates, audience and scope,
ranges, NaN, evidence IDs, disclaimers), rendering (slide count, null as "—", disclaimers on
every slide that needs one, native charts and tables, shapes within slide bounds, no network
access during generation) and the API (authentication, fail-closed production, size limit,
temp-file cleanup).

### Visual QA (optional, Windows with PowerPoint)

```powershell
python tools\render_with_powerpoint.py output\bravo_cxo_sample.pptx output\bravo_domain_head_sample.pptx --out qa_render
```

This exports every slide to PNG plus a PDF, using the locally installed Microsoft PowerPoint
through COM. It is a developer tool only. The engine itself has no Office dependency and
runs on Linux.

## Configuration and security

All settings are `ENGINE_*` environment variables, or a `.env` file (see `.env.example`).

| Variable | Default | Notes |
|---|---|---|
| `ENGINE_ENV` | `development` | `production` requires `ENGINE_API_KEY` or the service refuses to start |
| `ENGINE_API_KEY` | empty | Shared secret checked against the `X-Engine-API-Key` header (constant-time compare) |
| `ENGINE_HOST` / `ENGINE_PORT` | `127.0.0.1` / `8085` | Localhost by default |
| `ENGINE_MAX_REQUEST_BYTES` | 2 MiB | Larger bodies get `413` |
| `ENGINE_ENABLE_DOCS` | on in dev, off in prod | Swagger UI and OpenAPI JSON |

**API-key authentication.** When a key is configured, every `/api/v1/*` call must send
`X-Engine-API-Key: <key>`, otherwise it gets `401`. `/health` stays open for liveness probes.
Without a key, development mode is open and should be bound to localhost only. Any
non-development environment without a key **fails closed**: the app refuses to start, and
`/api/v1` would return `503`.

**Binding to a private interface.** An operator who needs the BRAVO backend on another host
to reach the engine should set `ENGINE_HOST` to that host's private IP (or publish the Docker
port only on it, e.g. `-p 10.0.0.5:8085:8085`). They should also set `ENGINE_ENV=production`
and an `ENGINE_API_KEY`, and restrict the port with a firewall. Never expose it publicly.

**Data handling.**
- Request bodies, KPI payloads and employee details are never logged. Logs record only the audience, slide count and duration.
- Input payloads are never persisted.
- Each deck is written to a fresh private temp directory (`tempfile.mkdtemp`, prefix `bravo-ppt-`), streamed back, and the directory is deleted by a background task once the response completes. A test checks this.
- There is no public file directory.
- No outbound network calls are made during generation; a test blocks sockets to prove it.

## The payload contract (summary)

The full schema is in `schemas/bravo_presentation.schema.json`, and the annotated examples are
in `examples/`. Key rules:

- **Period.** `period.type` must be `financial_quarter`. Q1 is Apr–Jun, Q2 Jul–Sep, Q3 Oct–Dec,
  Q4 Jan–Mar. Start and end dates must match the quarter exactly. A period that isn't closed
  is labelled "Partial period" throughout the deck.
- **Audience and scope.** `cxo` needs `scope.level=company` with domain rows. `domain_head`
  needs `scope.level=domain`, a `domain_id` and a `domain_name`, with business or unit rows.
  The upstream app must authorise and scope the payload; the engine does no user
  authentication itself.
- **Headcount.** `participation.headcount_is_approximate` must be `true`, and
  `required_disclaimer` is required. The engine always shows its own canonical disclaimer on
  every slide that shows participation percentages.
- **Values.** `company_values.value_method` must be `badge_name_keyword_mapping`, with
  `methodology_validated_by_hr=false`, plus an explicit numerator, denominator and
  `share_basis_label`.
- **Value ranges.** Percentages must be 0–100, Gini 0–1, and change percentages ≥ −100.
  NaN and Infinity are rejected, as are unknown fields.
- **Evidence.** Every narrative `evidence_metric_ids` entry must match a `metric_definitions`
  ID, or the payload is rejected. A statement with no evidence is shown as
  "Requires validation".
- **Slide count.** `slide_count` can be 8 (compact: no collaboration slide), 9 (standard) or
  10 (adds a methodology slide). `include_appendix` adds a full-scorecard appendix when
  there are more than 8 rows, plus a methodology slide.
- **Warnings.** `data_warnings[].applies_to` places a backend warning on specific slides.

## Current limitations

- Synchronous generation only (about a second per deck). There is no job queue; one can be
  added behind `services/file_output.py` without changing the API.
- One theme (`premium_consulting`). The default font is Calibri for portability; change it
  to Aptos in `presentation/theme.py` where that font is installed.
- Text sizing is enforced by contract length limits and fixed layouts. PowerPoint does not
  auto-shrink text when it renders, so very long labels are truncated with "…".
- Named-person appendices, forecasts and a local narrative model are out of scope for v1.
- Visual QA runs through PowerPoint on Windows. LibreOffice is not required or used.

## Future integration (not part of this milestone)

1. The BRAVO backend authenticates and authorises the user.
2. The backend builds the scoped report payload from its existing report service, following
   this contract.
3. The backend calls `POST /api/v1/presentations/generate` over a private, authenticated
   connection and streams the `.pptx` to the user.
4. Optionally, a local narrative model plugs into `app/planning/` to propose titles and
   commentary, with deterministic rendering and evidence checks unchanged.
