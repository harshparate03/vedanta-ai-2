# Production reliability review — 17 December 2026

This report describes verification performed in this session. Earlier reports in
the workspace describe earlier runs and are not substituted for current evidence.
The workspace already contained extensive uncommitted changes when this review
began. Those changes were preserved. No deployment, production restart, live
account creation, production mutation, credential rotation or Git commit occurred.

## Confirmed defects and fixes

| Finding | Root cause | Change and affected files |
|---|---|---|
| BUG-015: server cooldown shortened | `Math.min(seconds, 60)` silently capped 120/300 seconds | Preserve the full finite duration; elapsed-time countdown updates localized retry labels; invalid durations use 30 seconds. `static/js/care-guidance.js`, `test_care_guidance.cjs` |
| Cooldown lost on page reload | Saved server deadline was not passed to the browser | Serialize remaining seconds into the result page and disable retry immediately. `vedanta/views.py`, `templates/user/result.html`, frontend/backend regressions |
| Early retry in final fractional second | Backend truncated remaining time and only blocked values greater than one | Use ceiling and block every positive remainder. `vedanta/views.py`, `test_guidance_reliability.py` |
| Duplicate request while polling | Direct `load()` did not check the pending polling timer | Guard both direct loads and clicks. `static/js/care-guidance.js`, Node tests |
| Malformed HTTP 429 response bypassed cooldown | JSON parsing failed before applying rate limiting | Apply header/default cooldown before parsing; valid response duration replaces it. Frontend and Node regressions |
| BUG-014: malformed nested provider JSON could escape fallback | Candidate/part values were assumed to be dictionaries; AttributeError was not handled | Treat malformed shapes as invalid responses, retain diagnosis and unavailable care. `vedanta/ai_engine.py`, `test_guidance_reliability.py` |
| Duplicate model initialization | Global cache check and construction lacked synchronization | Lock initialization so concurrent first scans share one detector. `vedanta/ai_engine.py`, `test_production_reliability.py` |
| Model load failure became an inconclusive scan | Failed PyTorch loads returned an empty model list | Raise an explicit inference failure when all loads fail. Same engine/reliability tests |
| Unrestricted login attempts | Neither login route applied attempt limits | Shared durable hashed limits: 30 requests/IP and 10/IP+identity per 15 minutes; both routes share limits; responses include Retry-After. Password fields marked sensitive. `vedanta/views.py`, reliability tests |
| Hardcoded database password fallback | DB_PASSWORD defaulted to a fixed password | Default to empty; configured credentials still take precedence. `vedanta/settings.py` |
| No health probe | No health URL or Render health path existed | GET `/health/` checks SELECT 1, returns sanitized 503 on database failure, bypasses platform-settings reads, never loads inference or calls providers. `vedanta/health.py`, `vedanta/urls.py`, `vedanta/platform_config.py`, `render.yaml`, reliability tests |
| Dangerous legacy database smoke scripts | Direct scripts could create a predictable superuser, delete a matching account, or attach scans to an existing user in the configured database | Require SQLite memory, randomize synthetic identities/passwords, isolate image artifacts, add actual assertions. `test_auth_database.py`, `test_ai_detection_pipeline.py` |

The original BUG-014 provider outage cannot be reconstructed from local mocks.
Earlier reports record transient 503 errors; that historical observation does not
establish the present Render configuration. Existing bounded transport retries,
quota classification, schema validation and fallback behavior were retained and
tested. Current live image guidance succeeded with the configured local key/model.
No provider availability guarantee is implied.

## Actual validation

| Check | Status | Result/evidence |
|---|---|---|
| Baseline Django, development dependencies/SQLite | PASS | 342/342; `.cache/current-baseline-django.log` |
| Baseline JavaScript | PASS | 128/128; `.cache/current-baseline-node.log` |
| Final Django, PyTorch development dependencies/SQLite | PASS | 352 tests; `.cache/current-final-pytorch.log` |
| Final Django, ONNX-only/SQLite | PASS | 351 passed, 1 optional PyTorch skip; `.cache/current-final-onnx-sqlite.log` |
| Final Django, ONNX-only/local PostgreSQL | PASS | 351 passed, 1 optional PyTorch skip; `.cache/current-final-onnx-postgres.log` |
| Final JavaScript | PASS | 147/147; `.cache/current-final-node.log` |
| Targeted provider/security/concurrency regressions | PASS | 27/27; `.cache/current-targeted-final.log` |
| Legacy imperative authentication smoke | PASS | Explicit SQLite memory, added assertions; `.cache/current-legacy-auth.log` |
| Legacy imperative inference smoke | PASS | Actual ONNX, temporary artifacts, synthetic user, SQLite memory, added assertions; `.cache/current-legacy-inference.log` |
| Django system checks | PASS | No issues |
| Migration consistency | PASS | `makemigrations --check --dry-run`: no changes detected; fresh migrations exercised by both database suites |
| Production configuration security checks | PASS | Actual production settings with isolated database and synthetic secret: no deployment-check issues; `.cache/current-production-check.log` |
| Whitespace validation | PASS | `git diff --check` |
| Actual Gemini image request | PASS | Structured guidance, application guide, no provider error; `.cache/current-gemini-live-unrestricted.log` |
| Actual ONNX and PyTorch inference | PASS | Eight bundled images, 14 detections; counts/classes match; max confidence delta 0.000001490116, max coordinate delta 0.000122071px; `.cache/current-*-detections.json` |
| Synthetic actual service flow | PASS | 16 checks: registration/login, ONNX upload, real Gemini care/storage, result/history/reports/profile/settings/videos, EN/HI/GU PDFs, feedback, deletion; `.cache/current-live-flow.log` |
| Actual YouTube search | PASS | One search, one result; `.cache/current-external-services.log` |
| Public deployed homepage | PASS | One read-only request returned HTTP 200 in 23.562 seconds; includes network overhead and is not a cold-start benchmark |
| Windows ONNX memory sample | PASS | 286.0 MiB sampled peak, eight samples plus 16MP synthetic image, no torch imported; `.cache/current-memory-onnx.log` |

The optional inspection test executes in the development dependency run and is
legitimately skipped in ONNX-only environments. No PyTorch dependency was added to
Render. Node's default process isolation was blocked by sandbox spawn EPERM;
`--test-isolation=none` ran all cases successfully. Initial sandbox Gemini access
failed; the authorized network-enabled attempt passed. An initial memory command
selected an unavailable backend; its empty-model result is excluded, the loader
failure was fixed, and the explicit ONNX measurement is reported above.

Mocked provider tests cover 400/401/403/404, expired credentials, 408/429,
500/502/503/504, quotas, retry delays, missing keys, TLS/network failures and
malformed responses. These are failure-handling tests, not actual provider outages.
The frontend regressions cover 30/60/120/300-second cooldowns, invalid durations,
reloads, delayed browser timers, duplicate calls and malformed 429 bodies.

The supplied 560-check report has no runnable one-to-one inventory attached, so
its 545 PASS / 1 FAIL / 14 BLOCKED figures cannot honestly be recounted as this
run. Compared with the independently measured local baseline, backend coverage
grew from 342 to 352 tests and frontend coverage from 128 to 147, with no failures.
Repeated backend runs are not additional unique test cases.

## Feature coverage and remaining limits

| Area | Status | Coverage or exact remaining reason |
|---|---|---|
| Registration/login/logout/remember/expiry/CSRF | PASS | Existing authentication, password and session suites plus new cross-route attempt-limit regressions |
| Admin access and operations | PASS | Synthetic isolated admin/user accounts, role separation, existing admin suites; no live admin mutations |
| OTP generation/expiry/resend/single use/failure handling | PASS | Isolated automated suites and mocked delivery failures |
| Actual SMTP authentication/inbox delivery | BLOCKED | Current read-only authentication attempt ended with SMTPServerDisconnected; no mail sent, no inbox recipient approved. Previous report's success is not reused |
| Actual Render Brevo configuration/delivery | BLOCKED | No Render control-plane access or delivery logs; local SMTP configuration cannot validate Render's backend |
| Detection/upload validation | PASS | Existing corruption/format/size/non-plant/no-detection/low-confidence/privacy tests; actual ONNX samples and preprocessing/NMS regressions |
| Holdout accuracy/precision/recall/F1/confusion matrix | BLOCKED | No labeled holdout dataset supplied; bundled samples provide backend parity, not accuracy metrics |
| Multilingual UI/guidance/PDF behavior | PASS | Existing localization/Unicode/PDF tests and actual EN/HI/GU PDF downloads; original-text fallback retained |
| Interactive mobile/tablet/desktop/camera/theme | BLOCKED | Browser runtime initialized but no connected browsers were available (`[]`); Node/template tests pass but do not prove visual/device acceptance |
| Reports/ownership/corrupt data/multipage | PASS | Existing PDF/report/security suites plus actual downloads |
| Dashboard/profile/history/feedback/deletion/isolation | PASS | Existing suites and synthetic actual service flow; temporary image storage and isolated databases |
| Cross-restart application persistence | NOT RUN | No staging restart performed; PostgreSQL transaction/persistence tests do not prove deployment filesystem durability |
| SQLite/PostgreSQL/fresh migrations/constraints | PASS | Isolated memory SQLite and dedicated localhost PostgreSQL test database; no production migration executed |
| External API failure handling | PASS | Existing YouTube/cache and provider negative-case suites; one actual search also passed |
| Health/startup/dependencies/model load | PASS | New cheap probe, initialization/failure regressions, ONNX-only environment; no new dependencies |
| Linux Render memory/cold start/load tests | BLOCKED | No authorized isolated Linux staging target or Render metrics/log access; Windows memory excludes HTTP/database/PDF/provider overhead |
| Durable retained images | BLOCKED | Render ephemeral local disk is still used; selecting/configuring private object storage requires deployment configuration and migration planning |
| Production security settings/secrets | BLOCKED | Isolated deploy check and application suites pass; actual Render environment/logs and owner-managed rotation cannot be inspected/performed here |

Security testing was limited to this repository, isolated clients/databases and
read-only provider/public requests. No production exploit or load testing occurred.

## Render environment names (no secret values)

Required production settings: `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`,
`DJANGO_ALLOWED_HOSTS`, `DATABASE_URL` (or `DB_ENGINE`, `DB_NAME`, `DB_USER`,
`DB_PASSWORD`, `DB_HOST`, `DB_PORT`), `SERVE_STATIC_FILES`, `TRUST_HTTPS_PROXY`,
`VEDANTA_INFERENCE_BACKEND`, `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`.

Care guidance: `GEMINI_API_KEY`, optional `GEMINI_MODEL`,
`GEMINI_TIMEOUT_SECONDS`, `GEMINI_MAX_ATTEMPTS`; `GUIDANCE_TRANSLATION_ENABLED`
opts into external care translation. The current local model is
`gemini-3.5-flash-lite`; the same identifier appears in Google's current
[model catalog](https://aistudio.google.com/docs/models).

Email: `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL`, `BREVO_API_KEY` for Brevo; or
`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`/`SMTP_APP_PASSWORD` for SMTP.
Recovery controls: `RECOVERY_SECRET`, `RECOVERY_INLINE_WORKER`.
Other integrations/settings: `YOUTUBE_API_KEY`, optional `REPORT_PDF_FONT`,
`DJANGO_CSRF_TRUSTED_ORIGINS`. Render supplies `RENDER_EXTERNAL_HOSTNAME` and
`PORT`. Keep `VEDANTA_ENABLE_DEMO_LOGIN` disabled in production.

## Deployment checklist and readiness

1. Review the complete pre-existing workspace diff and this session's additions;
   choose the intended commit scope. No commit/push has been made here.
2. Back up PostgreSQL and private artifacts; review existing migration repair
   instructions. No new migration is introduced by this session.
3. Configure private environment values in Render; verify actual production
   `check --deploy`, Gemini image guidance, YouTube and email delivery.
4. Use `requirements-render.txt`, ONNX, one worker, and one BLAS/OMP thread;
   confirm the blueprint's `/health/` check on an HTTPS deployment.
5. Resolve durable private storage before promising retained images across
   redeployments. Never expose `.private` through static hosting.
6. Run `scripts/verify_release_flow.py --live` in an isolated ONNX environment;
   it enforces SQLite memory and synthetic accounts, sends no mail, and performs
   actual provider calls. Network access and valid credentials are required.
7. Complete browser/device acceptance, approved inbox OTP testing and isolated
   Linux memory/load testing. Inspect real Render startup/error logs and metrics.
8. Obtain explicit deployment authorization before deploying or restarting.

Assessment: local regression and actual provider/inference checks pass. Production
readiness remains conditional on the blocked deployment, email, storage and
browser/device checks above; a zero-blocker production sign-off is not justified.

Suggested Git summary: `fix guidance cooldowns, harden provider/model failures,
protect logins and add deployment health checks`. This is a proposed summary,
not a claim that a commit was created. Added regression and live verification
scripts are part of the reviewable workspace result.
