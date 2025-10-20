## Quick orientation for AI coding agents

This repository is a small Streamlit app (`gtag.py`) that analyzes landing pages and produces GTM/CM360 (Floodlight) conversion recommendations using an LLM (Claude via the `anthropic` package).

Key files
- `gtag.py` — single-file Streamlit app. Main entrypoint and the only runtime script.
- `requirements.txt` — pinned Python deps (streamlit, anthropic, requests, beautifulsoup4, pandas).

How the app is wired (big picture)
- Browser -> Streamlit UI (`gtag.py`) accepts a URL.
- `fetch_page_content(url)` uses `requests` + `BeautifulSoup` to extract text, interactive elements (buttons/links) and form counts; returns a summary string.
- `analyze_with_claude(page_content, url)` builds a detailed prompt and sends it to Anthropic/Claude. The function expects the model to return JSON matching an explicit schema (see "Model output schema" below). The app JSON-decodes the response and stores it in `st.session_state['analysis']`.
- UI components (columns, expanders, download buttons) render the results and provide exports (TXT/CSV/JSON) using `generate_txt_report` and `generate_csv_data`.

Important runtime and dev workflows
- Create and activate a Python 3.9+ virtualenv, then install dependencies:
  - python -m venv .venv
  - source .venv/bin/activate
  - pip install -r requirements.txt
- Run locally with Streamlit:
  - streamlit run gtag.py
- Secrets: the app reads `st.secrets["ANTHROPIC_API_KEY"]`. For local dev, place the key in `.streamlit/secrets.toml` (not committed). Example:
  ```toml
  [default]
  ANTHROPIC_API_KEY = "sk-..."
  ```

Project-specific conventions & patterns (do not change without checking UI behavior)
- LLM prompt and response contract is strict: the prompt asks Claude to "Respond ONLY with valid JSON in this exact format". The code strips fences and json.loads the string. Return shape keys are required: `totalOpportunities`, `pageType`, `recommendations` (array).
- Recommended activity names use underscores (e.g., `Contact_Form_Submit`). Counting methods accepted by UI: `standard`, `unique`, `per_session`.
- Categories used in UI include: `lead`, `purchase`, `signup`, `download`, `engage`, `contact`, `navigation`.
- Floodlight/CM360 is the downstream business flow: implementation expects Ad Ops to supply Floodlight activity IDs; store placeholders in exported CSV/TXT.
- UI state keys: `st.session_state['analysis']`, `['url']`, `['analyzed_at']`. Use these keys if adding features that depend on persisted analysis.
- CSS: `gtag.py` injects custom CSS via `st.markdown(...)` — maintain class names (e.g., `priority-high`, `css-selector`) if editing the front-end look.

Model output schema (exact fields the app expects)
- Top-level: `totalOpportunities` (number), `pageType` (string), `recommendations` (array of objects).
- Each recommendation object must include at least:
  - `elementType`, `description`, `activityName`, `category`, `countingMethod`, `priority`, `cssSelector`, `triggerType`, `customVariables` (array), `implementationNotes`, `businessValue`

Error modes observed in-code (handle these the same way)
- Network/requests errors: `fetch_page_content` returns (message, False) and UI shows `st.error(...)`.
- LLM parsing errors: `analyze_with_claude` catches JSONDecodeError and returns an error string which the UI surfaces via `st.error(...)`.

When editing or adding features, check these spots first
- LLM prompt (inside `analyze_with_claude`) — changing prompt format requires adapting json parsing and any downstream assumptions.
- Exports (`generate_txt_report`, `generate_csv_data`) — these rely on specific recommendation fields; keep them stable.
- Session-state keys — evolve them carefully to not break the UI rendering flow.

Minimal tests & smoke checks an AI can run locally
- Install deps in a virtualenv and run `streamlit run gtag.py`.
- Use a simple public URL (e.g., `https://example.com`) to verify the fetch and that the app handles unexpected/empty LLM responses gracefully.

Notes for AI agents: actionable priorities
- Preserve the strict JSON contract between the prompt and the parser. If you change the prompt, update parsing and error handling.
- Avoid adding new required fields to recommendation objects without updating exports and UI render paths.
- Use existing helper functions (`fetch_page_content`, `generate_txt_report`, `generate_csv_data`) when possible; they centralize behavior.

If anything here is unclear or you want me to include run-time examples or a sample `.streamlit/secrets.toml`, tell me which section to expand and I will iterate.
