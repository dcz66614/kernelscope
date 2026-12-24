# Third-party notices

KernelScope itself is MIT-licensed (see `LICENSE`). It depends on the
third-party packages below, pinned in `requirements.lock` (direct
dependencies declared in `pyproject.toml`; the rest are transitive).
SPDX identifiers were read from each installed distribution's metadata
(`License-Expression`, or its bundled license file where the metadata
only carried a classifier) on 2026-12-23. Each package remains under
its own license; this file is an inventory, not a relicensing.

| package | version | SPDX license | role |
|---|---|---|---|
| Jinja2 | 3.1.6 | BSD-3-Clause | transitive |
| MarkupSafe | 3.0.4 | BSD-3-Clause | transitive |
| Pygments | 2.21.1 | BSD-2-Clause | transitive |
| altair | 6.4.0 | BSD-3-Clause | transitive |
| anyio | 4.16.0 | MIT | transitive |
| attrs | 26.1.0 | MIT | transitive |
| certifi | 2026.11.20 | MPL-2.0 | transitive |
| charset-normalizer | 3.5.3 | MIT | transitive |
| click | 8.5.1 | BSD-3-Clause | transitive |
| h11 | 0.16.0 | MIT | transitive |
| idna | 3.22 | BSD-3-Clause | transitive |
| iniconfig | 2.3.1 | MIT | transitive |
| itsdangerous | 2.2.0 | BSD-3-Clause | transitive |
| jsonschema-specifications | 2025.9.1 | MIT | transitive |
| jsonschema | 4.26.0 | MIT | transitive |
| narwhals | 2.31.0 | MIT | transitive |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | direct (pyproject) |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | transitive |
| pandas | 3.1.2 | BSD-3-Clause | direct (pyproject) |
| pillow | 13.0.0 | MIT-CMU | transitive |
| plotly | 7.2.0 | MIT | direct (pyproject) |
| pluggy | 1.7.0 | MIT | transitive |
| protobuf | 7.37.1 | BSD-3-Clause | transitive |
| pyarrow | 26.0.1 | Apache-2.0 | transitive |
| pydeck | 0.9.4 | Apache-2.0 | transitive |
| pytest | 9.2.0 | MIT | direct dev (pyproject) |
| python-dateutil | 4.0.0 | BSD-3-Clause | transitive |
| python-multipart | 0.0.37 | Apache-2.0 | transitive |
| referencing | 0.37.0 | MIT | transitive |
| requests | 2.34.2 | Apache-2.0 | transitive |
| rpds-py | 2026.9.1 | MIT | transitive |
| ruff | 0.17.8 | MIT | direct dev (pyproject) |
| scipy | 1.18.1 | BSD-3-Clause (plus bundled components, see note) | direct (pyproject) |
| starlette | 1.11.2 | BSD-3-Clause | transitive |
| streamlit | 1.69.0 | Apache-2.0 | direct (pyproject) |
| typing_extensions | 4.16.0 | PSF-2.0 | transitive |
| tzdata | 2026.6 | Apache-2.0 | transitive |
| urllib3 | 2.8.1 | MIT | transitive |
| uvicorn | 0.58.0 | BSD-3-Clause | transitive |
| watchdog | 7.1.1 | Apache-2.0 | transitive |
| websockets | 17.4 | BSD-3-Clause | transitive |

Notes:

- SciPy's wheel bundles additional components (e.g. OpenBLAS,
  BSD-3-Clause; libquadmath, LGPL-2.1-or-later) listed in its own
  `LICENSE.txt`; the SciPy code itself is BSD-3-Clause.
- NumPy's expression covers its bundled components as declared in its
  distribution metadata.
- No dependency is used for telemetry, external APIs, LLM calls or GPU
  work. `requests`/`urllib3`/`certifi` etc. arrive transitively via
  Streamlit; product code (`src/`, `app.py`) imports no network module
  (checked in `reports/T012_privacy_offline.txt`).
- Playwright is not a runtime dependency (dev-only tooling, not in
  `pyproject.toml` / `requirements.lock`); it was used only to capture
  the five FR12 tab screenshots in `screenshots/` (see
  `screenshots/README.md`). UI evidence is Streamlit AppTest plus a
  local server smoke test (`reports/T010_ui.txt`) and those screenshots.
