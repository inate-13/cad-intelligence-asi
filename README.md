# CAD Intelligence & Engineering Drawing Analyzer

LIVE - https://cad-intelligence-v0rl.onrender.com/

Upload a DXF or STEP file, get back directly-extracted metadata plus a
clearly-labeled AI summary of it. No database — each request is
self-contained; the JSON export is just the same response serialized
client-side.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in GEMINI_API_KEY
```

Get a key at https://aistudio.google.com/apikey. `GEMINI_MODEL` defaults to
`gemini-3.1-flash-lite`. Available model names vary by account tier — list
yours with `client.models.list()` if the default 404s; `gemini-2.0-flash` and
`gemini-2.5-flash` are retired/unavailable to new keys as of this writing.

## Run

```bash
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Click one of the "try a sample" buttons, or drop
in your own `.dxf`/`.step`/`.stp` file.

## Testing a failure path

`sample_files/malformed.dxf` / `malformed.step` are plain text with the
respective extension — upload one to see the validation/error-message path.
Uploading a `.txt`/`.pdf` file exercises the extension-rejection path.

## Run tests

```bash
pytest
```

## Architecture

- `app/cad_extractor.py` — DXF via `ezdxf` (units, layers, entity counts,
  bounding box via `ezdxf.bbox.extents`). STEP via `steputils` (ISO 10303-21
  parser): header schema/version, entity counts, `PRODUCT` name, SI length
  unit, and a bounding box derived from `CARTESIAN_POINT` coordinates. Never
  fabricates a value; fields that aren't available are `null` and/or listed
  in `warnings`.
- `app/llm_analyzer.py` — sends *only* the extracted fields to Gemini. The
  system prompt forbids inventing numbers and requires an `assumptions` list
  for any interpretive claim. On any provider/parse failure it returns
  `analysis.error` instead of raising — the request still succeeds with the
  extraction data intact.
- `app/schemas.py` — the normalized `CadExtraction` / `LlmAnalysis` contract
  shared by extractor, LLM module, API, and frontend.
- `app/main.py` — FastAPI: extension/size validation → extraction → LLM →
  response. No persistence layer.
- `templates/index.html` — single-page vanilla JS UI. Extracted fields are
  tagged "Extracted"; the AI section is tagged "AI-generated" and lists
  observations/missing-information/assumptions separately from the summary.
  Sections are native `<details>` (collapsible, no JS needed); "try a sample"
  buttons fetch `/api/sample/{name}` and feed it through the same upload path.

## Known limitations

- STEP support is metadata-level (header, entity counts, product name, SI
  length unit, point-derived bounding box) — not a solid-geometry kernel.
  Curves/splines can extend slightly past the computed bounding box; this is
  called out in the response's `warnings`. Non-SI unit definitions
  (e.g. inch-based `CONVERSION_BASED_UNIT`) aren't resolved — `units` comes
  back `null` with a warning rather than a guess.
- DXF bounding box is 2D (width/height) from modelspace entities.
- No persistence: results exist only for the lifetime of the request/response
  (by design — not required by the brief, and avoids DB setup/migration time
  under the deadline). Refreshing the page loses prior results; re-upload to
  regenerate, or keep the downloaded JSON.
- No auth/rate-limiting — fine for a local evaluation tool, not for a
  multi-user deployment.
- LLM failures degrade to `analysis.error` rather than blocking the response,
  per the brief's reliability requirement — but that also means a bad/missing
  API key silently produces an incomplete UI section rather than a hard error;
  watch the "AI summary unavailable" message.

## What I'd improve next

- A real geometry kernel (e.g. `pythonocc`/OpenCascade) for STEP, to get
  exact solid bounding boxes/volumes instead of a point-derived approximation.
- STEP unit resolution for `CONVERSION_BASED_UNIT` (e.g. inch files).
- Deployment config (Dockerfile + host env secrets) once core workflow is
  confirmed locally.
