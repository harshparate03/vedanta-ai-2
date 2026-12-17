# Regression test report — 17 December 2026

Baseline at review: deployed `a1d9f6c`. Results below describe pre-release
the final code, not earlier failing development runs.

## Final automated results

| Run | Result | Evidence |
|---|---|---|
| PyTorch environment + isolated SQLite | 342 passed | `.cache/round2-final-pytorch-sqlite.log` |
| ONNX-only venv + isolated SQLite | 341 passed, 1 expected skip | `.cache/round2-final-onnx-sqlite.log` |
| ONNX-only venv + isolated local PostgreSQL | 341 passed, 1 expected skip | `.cache/round2-final-onnx-postgres.log` |
| `node --test test_*.cjs` | 128 passed | `.cache/round2-final-node.log` |
| Legacy auth/database script, wrapped with assertions | PASS in SQLite memory | `.cache/round2-legacy-auth.log` |
| `manage.py check` | No issues | Final command output |
| `makemigrations --check --dry-run` | No changes detected | Final command output |
| `check --deploy`, development QA settings | Five expected DEBUG/HTTPS/cookie/HSTS warnings | `.cache/round2-check-deploy-dev.log` |
| `check --deploy`, production security configuration and isolated database | No issues | `.cache/round2-check-deploy-production.log` |
| `git diff --check` | PASS | Final command output |

The ONNX skip is the offline PyTorch model-inspection test in
`test_model_inventory.py`; it requires Ultralytics/torch, intentionally absent from
the production dependency environment. It executes and passes in the PyTorch run.
Provider/PDF/email failure warnings inside passing suites are intentional mocked
negative cases, not unexpected production failures.

`TEST_CASES.csv` contains 513 documented rows: 502 PASS and 11 BLOCKED. Rows include
342 backend methods, 128 Node cases, integration steps, HTTP subcases and manual
acceptance entries; this is an inventory, not 513 unique standalone test executions.

`vedanta.qa_settings` clears DATABASE_URL before .env loading, forces localhost for
PostgreSQL and uses a dedicated test database name; SQLite uses memory. No mutation
test runs against Neon. The imperative legacy script was not run directly against
the configured production database. Its synthetic fixtures are scoped to memory.

## Mocked versus actual integration verification

**Mocked/controlled:** HTTP 400/401/403/404/408/429/500/502/503/504, invalid key
metadata, hard quota, Retry-After, network errors, TLS failure, malformed/truncated
JSON, cooldowns, concurrent requests, missing originals, OTP expiry/delivery errors,
authorization and hostile/boundary input. These prove handling of controlled
conditions; they do not force an actual provider outage or quota exhaustion.

**Actual:**

- Configured Gemini model successfully accepted a bundled image and structured
  output schema. Scientific name, severity, symptoms, causes, organic/chemical care,
  fertilizer, prevention and application guidance were returned and validated.
  Evidence: `.cache/bug014-fixed-live-api.log`.
- Synthetic account registration/login → actual ONNX upload → actual Gemini image
  guidance → stored treatment → English/Hindi/Gujarati PDFs → feedback → account
  cleanup passed in SQLite memory. Translation opt-in was enabled only inside this
  test process; production/.env settings were not changed. All 17 checks passed.
  Evidence: `.cache/round2-real-integration.json` and `.log`.
- One actual YouTube search passed; local SMTP authentication passed. No email sent.
  Evidence: `.cache/round2-live-services.json`.
- Separate backend processes produced predictions for eight bundled samples. All
  class/count pairs matched; maximum confidence delta 0.0000014901 and coordinate
  delta 0.0001221 px. Neither inference process imported the other backend.
  Evidence: `.cache/round2-model-parity.json`, `round2-*-inference.log`.

An early synthetic integration password was rejected by the existing similarity
policy; a nonsimilar synthetic password was used. An initial Gujarati PDF request
returned 503; the final actual three-language flow passed. Equivalent Indic digit
validation was reproduced and fixed, and diagnostics now distinguish translation
failures safely. No fake response or safety bypass was used to obtain a passing run.

## Module coverage

| Module | Coverage and result |
|---|---|
| Registration/login/remember | Valid, missing, malformed, oversized, mismatched, duplicate, weak and boundary values; PASS |
| Password reset/OTP | Expiry, throttling, encryption/delivery handling and password rules in isolated/mocked tests; PASS; actual inbox BLOCKED |
| User/admin authorization | Role separation, cross-account data, CSRF and POST-only mutation checks; PASS |
| Upload/detection | File format/content/size validation, privacy modes, persistence, actual ONNX and backend parity; PASS |
| Care guidance | Real image/JSON generation, structured validation, retry recovery, quotas, concurrency, preservation, application guide; PASS |
| YouTube | Existing recommendation/search/cache/security suites and one actual search; PASS |
| Reports/PDF | Ownership, print/download, extraction, Unicode, multipage text and actual three-language downloads; PASS |
| History/images | Saved scan count, filters, ownership, missing files and placeholders; PASS |
| Profile/settings/feedback | Validation, region/language/privacy persistence, synthetic real-flow feedback; PASS |
| Admin management | Dashboard/users/history/reports/models/audit actions and existing detection-count fix; PASS |
| Privacy/deletion/integrity | Private scans not retained, cleanup, constraints, migrated records, account cleanup; PASS |
| Light/dark/mobile | Theme, responsive JS and template suites PASS; pixel/device/browser acceptance BLOCKED |

## Performance and hosting investigation

The ONNX-only Windows process sampled a 269.4 MiB peak RSS for Django, annotation,
eight samples and a 16-megapixel synthetic image; torch was not imported. It excludes
HTTP request buffers, DB persistence, PDF and external guidance overhead. This is
not a Linux/Render 512 MiB guarantee. Evidence: `.cache/round2-onnx-memory.log`.

Three baseline public homepage requests returned 200 in 19.286, 0.226 and 0.220
seconds. These include client/network overhead. No cold start was deliberately
forced, so the first delay cannot be attributed exclusively to cold start from
this sample. Actual Render restart/memory metrics remain inaccessible.

Render Free has platform idle/cold-start and ephemeral-file constraints. Bounded
provider retries, finite polling and failed-translation cooldown reduce avoidable
repeat work; they cannot remove those platform constraints. One ONNX worker and
existing dependency specifications remain unchanged.

## Release limits

- No browser connection was available. No interactive/native-camera or visual
  theme/mobile test was claimed. Node DOM fixtures are not browser screenshots.
- Render API credentials/full logs/metrics and actual production email settings
  were not accessible. User confirmed default-model selection; this is not direct
  access to Render's API key value.
- Actual inbox delivery, persistent private object storage and controlled Linux
  load/memory/cold-start acceptance remain BLOCKED/PENDING as detailed in TEST_CASES.csv.
- No model weights/classes, dependency specs, Render YAML, production settings or
  migration files changed relative to the deployed baseline. No schema change was
  introduced; no new production migration/backup operation was necessary this round.
- GitHub push/deployment require approval. The live site still serves the previously
  approved version until then. Provider availability is never a 100% guarantee.
