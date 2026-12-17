# Vedanta.ai — bug-fix report

Date: 17 December 2026. Review baseline: deployed repository commit `a1d9f6c`.
This report captures pre-release verification. At review completion, no GitHub
push or production redeployment had occurred. The user subsequently approved
deployment. No production schema change, paid-service upgrade or production
test-account creation was performed during testing.

All mutation tests used isolated SQLite memory or local PostgreSQL test databases.
A read-only aggregate of saved guidance error codes was inspected in Neon. Real
provider checks used approved bundled images and synthetic local records, not
production users' images or diagnoses.

## Critical priority: BUG-014 — AI care guidance

**Module:** Gemini transport, AI engine, progressive guidance endpoint and browser
retry controller. **Severity/priority:** High / P1.

**Evidence and root causes:**

- Saved guidance included `guidance_error=gemini_http_503`. This is evidence of a
  provider-side temporary failure, not evidence of a missing API key. The local key
  was configured and successfully generated actual image-based JSON guidance.
- The user confirmed Render has `GEMINI_API_KEY` but no `GEMINI_MODEL`. Absence of
  that optional model variable selects `gemini-3.5-flash-lite`; the same default
  model passed actual image/structured-output checks. Render's key value and full
  service logs were not directly accessible and were not requested in chat.
- The previous implementation retried only 502/503/504 once after one second. It
  did not back off on 408/429/500 or network timeouts, respect provider Retry-After,
  distinguish hard quota exhaustion, or bound repeated browser polling.
- Failed-result retries had no persisted cooldown. Repeated clicks could generate
  more provider calls after each failure. Browser 202 polling could continue forever.
- `application_guide` was absent from the request schema and from synchronous
  analysis output, even though storage/templates already supported it.
- Older scans can also lose their original image on Render Free. Provider retry
  cannot recreate a missing upload; see BUG-016.

**Modified files:** `vedanta/gemini_client.py`, `vedanta/ai_engine.py`,
`vedanta/views.py`, `vedanta/apps.py`, `vedanta/checks.py`,
`vedanta/guidance_localization.py`, `vedanta/templatetags/ui_language.py`,
`vedanta/guidance_interface_translations.py`, `vedanta/interface_translations.py`,
`vedanta/management/commands/check_guidance_provider.py`,
`templates/user/result.html`, `templates/user/result_content.html`,
`static/js/care-guidance.js`, `.env.gemini.example`, `.env.production.example`.

**Implemented fix:**

- Validate nonempty credentials, model identifiers and bounded numeric settings;
  normalize an optional `models/` prefix. Configuration warnings leave YOLO usable.
- At most three attempts; exponential delays of 1 and 2 seconds for eligible
  failures, with a per-request socket timeout default of 12 seconds and a
  40-second retry budget checked between attempts. The retry delay cap is four
  seconds; longer Retry-After values return a cooldown instead of sleeping past
  the budget or retrying too early. This is not a hard realtime latency guarantee.
- Handle 400/401/403/404 without blind retries. Read standardized error metadata
  to recognize invalid API keys reported through HTTP 400, daily/zero quota and
  RetryInfo. Handle eligible 408/429/500/502/503/504 and network failures with bounded
  backoff; preserve TLS certificate verification.
- Log only validated error codes, status and attempt counts. No raw provider
  response, request prompt, image, credential or exception URL is logged.
- Preserve YOLO labels, boxes, confidence and stored diagnosis when guidance fails.
  Keep empty/unknown guidance instead of synthesizing treatment or unseen symptoms.
- Persist a retry cooldown; retain compare-and-set concurrency protection; stop
  browser polling after 30 pending responses. Retry controls recover after a bounded
  cooldown, and failed network requests retain the displayed diagnosis.
- Request and carry application guidance through deferred and synchronous/private
  flows. Older stored guidance without that field remains readable; advice is not
  fabricated to backfill it. Existing successful-guidance treatment backfill remains.
- Reuse secure transport for translation and cache translation failures briefly,
  avoiding another request on every page refresh. Preserve external-translation opt-in.

**Reproduce:** mock a 503 burst or timeout; submit repeated guidance requests for
the same pending/failed result; return 429 with Retry-After; inspect the old request
schema for application guidance. Reproductions use isolated records only.

**Expected:** bounded retries and meaningful notices, no duplicate concurrent
generation, safe manual recovery, intact diagnosis, valid provider-generated care.

**Actual/retest:** provider HTTP/configuration/schema/network/quota/TLS tests pass;
retry-controller tests pass; actual Gemini returned all nine requested care fields.
Actual ONNX upload → guidance → treatment persistence → English/Hindi/Gujarati PDF
downloads passed using a synthetic account in SQLite memory.

**Test IDs:** `test_guidance_reliability.GeminiTransportTests.*`,
`test_guidance_reliability.SavedGuidanceRetryTests.*`,
`test_image_guidance.ImageAnalysisTests.*`, `test_progressive_guidance.*`,
`test_care_guidance.cjs`, `LIVE_E2E_*` in TEST_CASES.csv.

**Status:** **PASS for application fixes and executed tests.** External provider
availability cannot be permanently guaranteed, and these changes have not been
deployed. Real Render failure/recovery and dashboard/metrics acceptance remain BLOCKED.

## BUG-012 — mismatched passwords display a required-field message

- **Module / severity / priority:** registration feedback; Medium / P2.
- **Root cause:** the shared field component hardcoded “Please fill in this field.”
  Browser custom validity was set but Bootstrap's visible feedback was not updated.
- **Files:** `templates/components/form_field.html`, registration template,
  `static/js/registration-validation.js`, `test_registration_feedback.py`,
  `test_registration_validation.cjs`.
- **Fix:** optional field-specific feedback; confirmation explicitly uses
  “Passwords do not match.” Dynamic feedback and custom validity use the existing
  language catalog. Truly empty required values still get the required-field message.
- **Reproduce:** enter valid password and a different nonempty confirmation; submit.
- **Expected / actual:** localized mismatch message, HTTP 400 on server submission,
  no account created. Django three-language checks and JS DOM fixtures pass.
- **Tests:** `RegistrationFeedbackTests.test_bug012_and_bug013_specific_feedback_in_all_languages`;
  BUG-012/013 cases in `test_registration_validation.cjs`.
- **Status:** **PASS automated retest**; native browser presentation BLOCKED without
  an available browser session.

## BUG-013 — malformed email displays a required-field message

- **Module / severity / priority:** registration feedback; Medium / P2.
- **Root cause:** same generic feedback component; email validity did not update
  the visible error text. Backend malformed-email rejection already worked.
- **Files:** same registration files as BUG-012.
- **Fix:** registration email feedback uses “Please enter a valid email address.”
  JS distinguishes an empty required value from an email type mismatch and clears
  stale custom validity as the value is corrected. Other forms retain their defaults.
- **Reproduce:** fill registration with `not-an-email` and otherwise valid inputs.
- **Expected / actual:** localized valid-email message; HTTP 400; no account.
  English, Hindi and Gujarati server/template/JS cases pass.
- **Tests/status:** same three-language test and BUG-013 JS cases; **PASS automated**,
  browser-native visual acceptance BLOCKED.

## Previously fixed bugs: regression results

No unnecessary rewrites of working fixes were made. Previously published fixes
remain in the workspace and are included in the complete suites.

| Bug | Module; severity/priority | Existing root cause / preserved fix | Test ID | Expected / actual retest | Status |
|---|---|---|---|---|---|
| BUG-001 | Registration; High/P1 | Local ValidationError import shadowed the handler; module-level exception handling retained. | `test_bug001_invalid_email_is_400_without_account` | Malformed/oversized email returns 400; no account. PASS. | PASS |
| BUG-002 | Consent; High/P1 | Unnamed checkbox and absent backend agreement check; both retained. | `test_bug002_consent_must_be_explicit` | Missing/false consent rejected; checked consent accepted. | PASS |
| BUG-003 | Scan lookup; High/P1 | Unvalidated query/session IDs reached numeric lookup/URL reversal; bounded positive ID validation retained. | `test_bug003_invalid_scan_ids_never_raise_500` | Invalid IDs return 404, not 500. | PASS |
| BUG-004 | Sessions; Medium/P2 | Remember checkbox was not submitted and expiry was unconditional; explicit expiry retained. | `test_bug004_login_session_expiry_tracks_remember_checkbox` | Browser-session versus persistent cookies match selection. | PASS |
| BUG-005 | Password policy; High/P1 | Server policy/confirmation already worked; client validity was missing. Existing policy retained and visible feedback refined for BUG-012. | `test_password_security.py`, `test_registration_validation.cjs` | Weak/mismatched passwords rejected; valid password hashed. | PASS |
| BUG-006 | Policy pages; Medium/P2 | Missing public policy routes and links; existing pages/links retained. | `test_bug006_policy_links_resolve_in_three_languages` | Linked pages return 200 in all languages. | PASS |
| BUG-007 | PDFs; High/P1 | OS-dependent font coverage; packaged Noto fonts and script shaping retained. | `test_bug007_and_bug010_portable_unicode_pdf_and_text_extraction`, `LIVE_E2E_actual_pdf_*` | Actual English/Hindi/Gujarati downloads and glyph/extraction tests pass. | PASS |
| BUG-008 | Logout/CSRF; High/P1 | GET logout and navigation links; POST/token forms retained. | `test_bug008_logout_requires_post_and_csrf_for_user_and_admin` | GET 405, tokenless POST 403, valid POST logs out. | PASS |
| BUG-009 | SQLite migrations; High/P1 | Historical constrained-field removal rebuilt an invalid table; published replacement migration retained unchanged. | `test_bug009_fresh_sqlite_migration_chain`, original-applied and legacy migration tests | Fresh SQLite, already-applied compatibility and PostgreSQL suites pass. | PASS |
| BUG-010 | PDF extraction; Medium/P2 | Shaping substituted ligatures/private glyph codes; logical Unicode ActualText retained. | `test_bug010_multipage_indic_text_is_not_duplicated_or_lost` | Source strings and multipage text preserved. | PASS |
| BUG-011 | Privacy documentation; High/P1 | README incorrectly implied private results persisted; response-only disclosure retained. | `test_bug011_private_scan_documentation_matches_response_only_behavior`, `test_private_uploads.py` | No private-scan persistence; documentation matches. | PASS |

The test IDs without module prefixes above are in `test_reported_bugs.py`.

Preserved-file and reproduction inventory for those existing fixes (no new
migration/history rewrite or reimplementation was needed):

| Bug | Files holding the existing fix | Reproduction input/action |
|---|---|---|
| BUG-001 | `vedanta/views.py` | Submit malformed/over-150-character login email to registration. |
| BUG-002 | Registration template, `vedanta/views.py` | POST registration without checked terms. |
| BUG-003 | `vedanta/views.py` | Request result with text, negative, zero or overflowing session ID. |
| BUG-004 | Login template, `vedanta/views.py` | Compare login with Remember Me unchecked/checked. |
| BUG-005 | `vedanta/password_validation.py`, views, registration JS/template | Submit weak password or differing confirmation. |
| BUG-006 | `vedanta/urls.py`, public policy templates, registration/footer | Follow policy links as anonymous user in each language. |
| BUG-007 | `vedanta/reports.py`, `vedanta/pdf_text.py`, `static/fonts/*` | Generate a report containing Hindi/Gujarati text. |
| BUG-008 | `vedanta/views.py`, navigation components/CSS | GET logout, then tokenless and CSRF-valid POST. |
| BUG-009 | Existing `0014_sqlite_safe_notification_cleanup.py` replacement; `MIGRATION_REPAIR.md` | Build fresh SQLite or simulate original 0014 already recorded. |
| BUG-010 | `vedanta/pdf_text.py`, reports | Extract ligatures/Indic text and split long text across pages. |
| BUG-011 | README, privacy/FAQ templates and translations | Disable saved history and scan a synthetic image; inspect persistence/disclosures. |

## Additional confirmed findings

### BUG-015 — name length not validated before database writes

**Module / severity / priority:** registration and user profile; Medium/P2.
Registration and profile accepted a name part longer than the auth model's
150-character limit on SQLite. PostgreSQL enforces that limit, so unchecked writes
were unsafe there. The recorded pre-fix reproductions observed SQLite acceptance;
a pre-fix production HTTP 500 was not induced or claimed.

`vedanta/views.py` now validates both name parts against the model field limits
before writing. Existing valid limits are preserved. `test_registration_feedback.py`
checks 151-character rejection, 150/150 acceptance and preservation of an existing
profile on rejection. Reproduce by posting a 151-character first or last name.
Expected/actual: 400 without an invalid account/profile update; boundary accepted.
**PASS on final isolated SQLite and PostgreSQL suites.**

### BUG-016 — saved image URLs can point to lost ephemeral files

**Module / severity / priority:** history/dashboard/result images; Medium/P2.
Templates rendered stored paths even when the file had disappeared. They now use
`available_scan_image` and the existing placeholder. A scoped browser error handler
also handles a file disappearing between HTML generation and image fetch, without
a retry loop. Original record paths, ownership checks and diagnoses are preserved.

**Files:** `vedanta/templatetags/scan_images.py`, affected user/admin history and
dashboard templates, result partial, user/admin base templates,
`static/js/scan-image-fallback.js`.
**Tests:** missing-image tests in `test_guidance_reliability.py`,
`test_scan_image_fallback.cjs`, existing private-upload authorization cases.
Reproduce by removing a synthetic scan image; expected/actual: placeholder and
honest unavailable-image notice, no pointless provider call, unchanged record.
**PASS for broken-link mitigation.** Permanent image retention is not solved by
a placeholder; external private storage remains an unconfigured follow-up.

### BUG-017 — equivalent Indic numeral glyphs rejected as changed quantities

**Module / severity / priority:** guidance translation validation; Medium/P2.
Literal numeric-token comparison rejected numerically equivalent Hindi/Gujarati
digits. `numeric_tokens` normalizes decimal glyphs only, preserving comparison of
actual values and separators. It still rejects 10→20 and missing quantities.

**Files:** `vedanta/guidance_localization.py`, `test_guidance_localization.py`.
**Test:** `test_equivalent_indic_digits_preserve_quantities_but_changed_values_fail`.
Reproduce with source `10 g` and translated `૧૦ g`; expected/actual: equivalent
digits accepted, changed amounts rejected. **PASS.** An earlier actual Gujarati
PDF attempt returned 503 without a captured translation reason; that incident
cannot be attributed exclusively to numeral formatting. Final actual multilingual
integration passed. New translation diagnostics report safe failure categories.

## Remaining limitations

- Browser session list was empty. Pixel-level light/dark/mobile checks, camera
  permissions and native validation bubbles are BLOCKED; their unit/template
  regressions pass. No browser-based end-to-end claim is made.
- Actual email authentication passed locally, but no email was sent. Inbox/OTP
  delivery and Render's email configuration remain BLOCKED for direct acceptance.
- Provider outages, quotas and cold starts cannot be eliminated by application
  retries. Runtime Render logs/metrics were inaccessible; server restart causes
  and Linux memory safety cannot be conclusively verified from local results.
- No durable storage account/integration was provisioned. Lost originals cannot
  be recovered by retrying guidance; rescan when an original is missing.
- This round has not been pushed or deployed. Production acceptance must follow
  approval, using the deployment checklist.

Sources: [Gemini retry guidance](https://aistudio.google.com/docs/troubleshooting),
[structured output](https://aistudio.google.com/docs/structured-output),
[Render Free constraints](https://render.com/docs/free).
