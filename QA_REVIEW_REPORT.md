# Vedanta.ai defect review — 17 December 2026

**Subsequent verification:** the actual Neon snapshot has now been backed up,
restored to isolated local PostgreSQL, and rehearsed successfully. All 23 public
table fingerprints matched before rehearsal, zero forward schema operations were
planned, and application data remained unchanged afterward. See
`BACKUP_REHEARSAL_REPORT.md`. The production-snapshot rehearsal gate listed below
was pending at the time of the initial review and is now satisfied for that
snapshot. GitHub push, deployment and browser acceptance remain pending.

Changes are local and unpushed. No deployment or production migration was performed.
The tested implementation is the local project corresponding to the repository
copy created earlier in this session, plus the changes described here. The public
Render deployment still runs its previously deployed code.

## Results

| Verification | Actual result | Status |
|---|---|---|
| `python manage.py check` under isolated QA settings | No issues | PASS |
| `python manage.py check --deploy` under development QA settings | Five expected DEBUG/HTTPS/cookie/HSTS warnings | PASS as diagnostic; not production-ready settings |
| `check --deploy` with production security settings and isolated in-memory database | No issues | PASS |
| `makemigrations --check --dry-run` | No changes detected | PASS |
| Full backend suite, PyTorch environment, SQLite | 318 passed | PASS |
| Full backend suite, ONNX-only venv, SQLite | 317 passed, 1 expected skip | PASS |
| Full backend suite, ONNX-only venv, local PostgreSQL test DB | 317 passed, 1 expected skip | PASS |
| `node --test test_*.cjs` | 117 passed | PASS |
| Independent PyTorch / ONNX inference | All 8 bundled images matched classes/counts | PASS |
| Hindi/Gujarati PDF previews | Raster previews inspected; glyphs rendered | PASS |
| Full interactive browser walkthrough, light/dark visual comparison | No browser session available | BLOCKED |
| Production Render verification of these changes | Not deployed; approval required before push/deploy | BLOCKED |

The skipped ONNX test is
`AdminModelInventoryTests.test_inspection_command_records_measurements_and_sample_scope`:
it requires offline PyTorch/Ultralytics inspection dependencies, intentionally absent
from the lean Render environment. It passes in the PyTorch suite. A pre-existing
PyTorch loader mock test now explicitly selects PyTorch rather than inheriting the
ONNX environment setting.

Backend test logs contain deliberate mocked email/API/PDF failure messages used to
verify error handling. They are not failing test results. The initial unprivileged
Node invocation hit sandbox `spawn EPERM`; the exact requested command passed when
run with permission to create its child processes.

## Bug-by-bug report

Test identifiers below are methods in `test_reported_bugs.py`, unless another file
is named. PASS means the specified regression was successfully retested; it does
not imply a deployed production fix or exhaustive browser coverage.

| Bug | Exact root cause | Modified files / change | Regression test ID | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|
| BUG-001 | Function-local `ValidationError` import shadows the module import throughout `user_register`; an invalid email raises before that local assignment, so the exception handler raises `UnboundLocalError`. | `vedanta/views.py`: remove shadowing import; retain email validation. | `test_bug001_invalid_email_is_400_without_account` | Malformed/overlong emails return 400; no account created. | All tested invalid inputs return 400; no new user. | PASS |
| BUG-002 | Consent checkbox had no `name`, so it was never submitted; backend never checked agreement. | `templates/authentication/register.html`, `vedanta/views.py`: submit `terms` and require explicit checked value; translate message. Existing valid registration fixtures updated. | `test_bug002_consent_must_be_explicit` | Missing/false consent rejected; checked consent accepted. | Invalid values return 400; valid consent permits registration. | PASS |
| BUG-003 | Unvalidated query/session value reached a numeric primary-key lookup; broad error handling could leave malformed values for URL reversal. | `vedanta/views.py`: normalize and bound positive ASCII numeric IDs before querying or constructing URLs. Existing ownership checks remain. | `test_bug003_invalid_scan_ids_never_raise_500` | Text, negative, zero, decimal, huge or non-ASCII numeric IDs return 404. | All covered cases return 404. | PASS |
| BUG-004 | Remember checkbox lacked a submitted name; login always used default persistent session lifetime and a persistent profile cookie. | `templates/authentication/login.html`, `vedanta/views.py`: explicitly select browser-session or configured persistent lifetime; align profile cookie. Registration defaults to browser-session expiry. | `test_bug004_login_session_expiry_tracks_remember_checkbox` | Unchecked: session cookies; checked: persistent cookies and configured expiry. | Both session state and cookie attributes match the choice. | PASS |
| BUG-005 | Backend password policy and confirmation checks already existed and passed; frontend lacked confirmation/complexity custom validity, despite `novalidate` Bootstrap forms. | `static/js/registration-validation.js`, registration template: add client validity using the existing policy and localized messages. Backend checks retained. | `test_bug005_missing_mismatched_and_weak_passwords`; `test_registration_validation.cjs`; existing `test_password_security.py` | Missing/mismatched/weak passwords rejected; valid matching password accepted and hashed. | Server and frontend regressions pass. No backend bypass found. | PASS |
| BUG-006 | Registration mentioned terms/privacy without links; no policy routes/pages existed. | `vedanta/urls.py`, new `templates/public/terms.html`, `privacy.html`, registration and footer: add accessible links and translated public pages. | `test_bug006_policy_links_resolve_in_three_languages` | Links resolve to successful pages in English/Hindi/Gujarati. | Routes return 200 and localized labels are present. | PASS |
| BUG-007 | Default PDF font depended on Windows Nirmala; Linux fallback fonts do not provide the required Indic coverage. | `static/fonts/*`, `vedanta/reports.py`, new `vedanta/pdf_text.py`: bundle licensed Noto Latin/Devanagari/Gujarati fonts, select contiguous script runs, retain HarfBuzz shaping. No dependency spec changed. | `test_bug007_and_bug010_portable_unicode_pdf_and_text_extraction`; existing `test_hindi_gujarati_pdf_generation` | Portable PDF generation with rendered Indic glyphs and original text. | PDF headers, raster rendering and source-text extraction pass; previews inspected. | PASS |
| BUG-008 | Shared logout view accepted GET; navigation used links, enabling logout without a CSRF-protected form. | `vedanta/views.py`, user/admin/public navigation components, three CSS files: POST-only endpoint and CSRF-token forms; button styling follows existing navigation selectors/themes. | `test_bug008_logout_requires_post_and_csrf_for_user_and_admin`; `test_bug008_navigation_has_post_forms_without_logout_links` | GET 405 and session retained; tokenless POST 403; valid POST logs out. | All assertions pass for both roles and both logout routes. | PASS |
| BUG-009 | Historical migration 0014 removes `AdminNotificationReceipt.user` while a unique constraint still references it. SQLite's table reconstruction raises `FieldDoesNotExist`. | New `0014_sqlite_safe_notification_cleanup` replacement deletes the obsolete model directly, with equivalent final state. Original migrations unchanged. Existing migration preservation test targets the replacement graph node. See `MIGRATION_REPAIR.md`. | `test_bug009_fresh_sqlite_migration_chain`; `test_bug009_already_applied_original_has_no_forward_operations`; existing `SchemaMigrationTests.test_existing_treatments_and_scan_severity_survive_migration` | Fresh SQLite schema builds; original-applied installation has no new forward schema plan; legacy scan/treatment values survive later migrations. | Fresh and compatibility/preservation checks pass; full PostgreSQL suite passes. | PASS in isolated databases; actual production snapshot rehearsal pending |
| BUG-010 | Shaping substitutes Latin ligatures and Indic private glyph codes; direct PDF extraction loses original logical Unicode. ReportLab mutates fragments during shaping. | `vedanta/pdf_text.py`, `vedanta/reports.py`: capture original text before shaping, emit semantic PDF `ActualText`, preserve text across page splits; disable unnecessary Latin font shaping. | `test_bug007_and_bug010_portable_unicode_pdf_and_text_extraction`; `test_bug010_multipage_indic_text_is_not_duplicated_or_lost`; existing video/PDF extraction test | Exact English/Hindi/Gujarati samples extract; multipage content is neither lost nor duplicated. | All language samples match; 180 repeated Indic tokens preserved; existing multi-page/video PDF test passes. | PASS |
| BUG-011 | README claimed private scans retained diagnoses/treatments after discarding images. Actual upload flow returns private results only and saves no scan/result/treatment/report rows. Public FAQ already described that correctly. | `README.md`, new privacy page, `vedanta/interface_translations.py`, Hindi/Gujarati catalogs: document response-only private scans, external AI processing, deletion behavior, browser storage and ephemeral hosting images. | `test_bug011_private_scan_documentation_matches_response_only_behavior`; existing private-upload/persistence tests | Documentation agrees with actual persistence behavior and public disclosure. | Incorrect README claim removed; policy and existing privacy tests pass. | PASS |

## Coverage and preservation

- Existing tests cover user/admin access control, registration/password recovery,
  detection upload validation, private uploads, scan/treatment persistence,
  report/PDF permissions, feedback, admin tools, settings, localization, sessions,
  responsive templates and theme behavior. Theme unit tests cover light/dark
  preference application; they do not replace a real browser visual inspection.
- New server/client regressions extend the suite from 305 to 318 backend tests
  and 115 to 117 Node tests.
- `vedanta.qa_settings` blocks the Neon URL before `.env` loading. SQLite uses
  memory; PostgreSQL is forced to loopback and a dedicated test database. Database
  tests never target Neon or production records. PostgreSQL test data is destroyed
  by Django after verification.
- PyTorch inference used the existing development environment, without importing
  ONNX Runtime. ONNX used `.cache/qa-onnx`, with no torch installed/imported.
  Both wrote prediction JSON independently before comparison. Maximum confidence
  difference: 0.0000014901; maximum coordinate difference: 0.0001221 pixels. This
  is parity on bundled samples, not a new disease-accuracy evaluation.
- Dependency specification files, model weight files, `render.yaml`, production
  settings and historical migration files are unchanged. The fresh ONNX venv
  resolves the already-existing requirement ranges; installed versions can differ
  from the existing development environment. No application dependency upgrade
  was introduced.
- No API keys were printed, committed, pushed or deployed. Live external APIs and
  inbox delivery were not retested during this bug-fix review. External-service
  behaviors in the regression suites use mocks. Real inference is offline.

## Remaining issues and release gates

1. The changes have not been pushed or deployed. The public link cannot yet
   demonstrate these fixes. A post-approval staging/Render smoke test is required.
2. No browser session was available for interactive screenshots, camera/device
   permissions or light/dark pixel-level comparisons. Automated theme, responsive,
   localization and template checks pass. Full browser visual acceptance is BLOCKED.
3. Rehearse the migration plan on a restored production snapshot before release.
   This review verified fresh and original-applied simulations, not an actual
   production backup. No production migration history was changed.
4. Actual email inbox delivery, provider quotas and live third-party credentials
   require a separate integration verification. No unsolicited email was sent.
5. Render Free retains ephemeral uploads; restarts/redeployments can remove stored
   images. Private durable object storage is a separate project change.
6. Eight model samples do not establish real-world diagnostic accuracy, Linux
   production memory limits, load capacity or complete vulnerability absence.
7. A custom `REPORT_PDF_FONT`, if set, still needs to point to an existing valid
   file. The default now uses packaged fonts and needs no Windows font path.

## Evidence and reproduction

Logs are in `.cache/qa-pytorch-sqlite-final.log`,
`.cache/qa-onnx-sqlite-final.log`, `.cache/qa-onnx-postgresql-final.log`,
`.cache/qa-node.log`, `.cache/qa-deploy-production.log` and
`.cache/qa-deploy-development.log`. PDF previews are in
`.cache/qa-report-previews/{en,hi,gu}.pdf` with raster PNGs beside them.

For safe local commands, set `DJANGO_SETTINGS_MODULE=vedanta.qa_settings`.
Run `python manage.py check`, `python manage.py makemigrations --check --dry-run`,
and `python manage.py test --noinput`. Set `QA_DB_ENGINE=postgresql` only for the
isolated local PostgreSQL run. Run `node --test test_*.cjs` for frontend tests.
Use the ONNX venv with `VEDANTA_INFERENCE_BACKEND=onnx`; use the development
environment with `VEDANTA_INFERENCE_BACKEND=pytorch`. The PyTorch environment's
deployment helpers were supplied from `.cache/qa-pytorch-deps` through PYTHONPATH.

Use `scripts/verify_inference_backend.py` separately in each backend environment
to reproduce offline predictions. Development `check --deploy` warnings are
expected; security checks must also be run with actual production settings on
staging before release.
