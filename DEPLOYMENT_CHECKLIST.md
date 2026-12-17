# Deployment checklist — pending approval

Review the three reports and TEST_CASES.csv before approving a push or redeploy.
Pre-release review completed; the user subsequently approved deployment.
Post-deployment verification must still be recorded. No paid service was provisioned.

## Before approval

- [x] Confirm default Gemini model with actual bundled-image/JSON verification.
- [x] User confirms Render has GEMINI_API_KEY; optional GEMINI_MODEL is absent.
- [x] Run isolated SQLite/PostgreSQL, PyTorch/ONNX and complete JS suites.
- [x] Verify actual ONNX → Gemini → three-language PDF flow using synthetic data.
- [x] Verify model weights, dependency specifications, Render YAML, production
  settings and migration history are unchanged from deployed `a1d9f6c`.
- [x] Keep .env, .private, test artifacts, backups and private data out of GitHub.
- [x] User approved the reviewed changes and production deployment.
- [x] Fresh Neon backup and isolated restore/rehearsal passed before this release.
  Existing backup/rehearsal reports remain available; this round changes no schema.

## Render settings to confirm, without posting secret values

Keep Python 3, requirements-render.txt, ONNX inference, one Gunicorn worker, existing
PostgreSQL DATABASE_URL and production HTTPS/host/CSRF settings. Do not install the
development PyTorch requirements into the lean Render service.

```text
Build: pip install -r requirements-render.txt && python manage.py collectstatic --noinput
Start: python manage.py migrate --noinput && gunicorn vedanta.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --timeout 180
VEDANTA_INFERENCE_BACKEND=onnx
OMP_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1
GEMINI_API_KEY=<existing private server secret>
GEMINI_MODEL=gemini-3.5-flash-lite   # optional: same default when absent
GEMINI_TIMEOUT_SECONDS=12           # optional, validated 1..20
GEMINI_MAX_ATTEMPTS=3               # optional, validated 1..3
```

- [ ] Check care configuration with `python manage.py check_guidance_provider`.
  It does not make a live request unless `--live` is explicitly used.
- [ ] If an approved console/job is available, run `check_guidance_provider --live`
  with the bundled image. It prints status/field-presence only, never the key.
  Render Free may not provide an interactive service shell.
- [ ] Verify GUIDANCE_TRANSLATION_ENABLED=1 only if external guidance translation
  is intended/approved. Preserve opt-in; otherwise original guidance plus a notice
  is intentional, and a selected-language PDF may return 503 instead of pretending
  an untranslated report is translated.
- [ ] Verify actual Render email backend separately. Local SMTP authentication is
  not proof of Render delivery; use the existing Brevo HTTPS backend and verified
  sender configuration where SMTP restrictions apply. Do not share SMTP/Brevo keys.
- [ ] Confirm Render free-hour/build limits and inspect sanitized deployment logs.

## Storage follow-up — not provisioned

Render Free local uploads are ephemeral; a restart, redeploy or spin-down can lose
them. Placeholders now prevent broken image presentation, but do not restore lost
files. Old scans with a missing original need a new upload before image-based
guidance can be generated again. Database backups alone do not include upload files.
[Render storage/idle limitations](https://render.com/docs/free).

One candidate is **Cloudflare R2 Standard**: its published allowance includes
10 GB-month storage, 1 million Class A operations and 10 million Class B operations
per month. Usage beyond the allowance can cost money; review billing controls
before enabling anything. No account, bucket, paid plan or dependency was added.
[R2 pricing](https://developers.cloudflare.com/r2/pricing/).

For a future approved integration: keep the bucket private, preserve Django
ownership checks for originals/annotated images, use restricted server credentials
and short-lived authorized access, and migrate existing files with a backup and
rollback plan. Never enable public r2.dev access for private scan artifacts.
[R2 public-access defaults](https://developers.cloudflare.com/r2/buckets/public-buckets/).

## After an approved deployment

- [ ] Confirm the exact reviewed commit is Live; check no migration/config errors.
- [ ] Re-run public policy/login and CSRF-safe smoke checks.
- [ ] With an authorized test environment/account, verify registration messages
  for empty, mismatch, malformed email and oversized names in all three languages.
- [ ] Verify scan result appears before asynchronous guidance, Retry Guidance
  works, API failure preserves diagnosis, and successful care is not regenerated.
- [ ] Verify old missing images show placeholders and an honest rescan notice.
- [ ] Download English/Hindi/Gujarati PDFs from a completed test scan.
- [ ] Complete desktop/mobile light/dark visual review and camera permission checks.
- [ ] Verify actual OTP inbox delivery to an approved test inbox.
- [ ] Watch Linux process memory, restarts, response times and classified provider
  errors. Do not assume Windows RSS proves Render memory safety.
- [ ] Keep the previous code revision and database/upload backup available for
  rollback; do not fake/unapply historical migrations or delete user records.

Free-service cold starts cannot be guaranteed away by this patch. Avoid unbounded
polling or uptime pings that consume the free allowance. No paid upgrade is authorized.
