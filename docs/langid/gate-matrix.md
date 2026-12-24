# Gate Matrix

| Gate | Status | Actual evidence |
|---|---|---|
| G1 Clean build | PASS | Python 3.12.12 fresh no-extras venv: 71 passed; Python 3.12.12 `.venv` with pinned ML extras: 71 passed; Node 24.24.0: 2 passed; WSGI `/`, `/health`, `/favicon.ico` 200 and `/message` smoke 200; Gunicorn `/`, `/health`, `/favicon.ico`, `/message` smoke 200. |
| G2 Safe integration | PASS (engineering) | Predictor normalization/size boundary tests, threshold equality/below tests, missing/corrupt metadata tests, inference failure tests, Flask same/different/suppressed/follow-up/disabled tests, and WhatsApp regression tests pass. Real artifact validation remains in G4. |
| G3 Browser workflow | BLOCKED | Playwright Chromium could not be provisioned on Ubuntu 26.04 (`chromium` unsupported). Flask/test-double card behavior is implemented and unit-covered, but no real desktop/narrow-viewport browser run or screenshot is available. |
| G4 Real-model and review | BLOCKED | Both candidate Hugging Face dataset endpoints returned HTTP 401. Rights, exact revision/files/schema, 150-example independent reviewed set, and two Shona-proficient reviewers are unavailable. No real model or invented metrics exist. |
| G5 Portfolio handoff | INCOMPLETE / BLOCKED | README setup, privacy, limitations, data/review tooling, and verification evidence are present. Final PR URL/head SHA, browser recording or screenshots, and real-model G4 evidence remain blocked. |
