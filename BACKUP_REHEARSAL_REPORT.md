# Neon backup and migration rehearsal

Completed on 17 December 2026. Production was accessed read-only for a consistent
snapshot; no live migrations, GitHub push or deployment were performed.

| Check | Result |
|---|---|
| Consistent Neon snapshot and custom-format backup | PASS |
| Backup SHA-256 checked before restoration/rehearsal | PASS |
| Backup restored into a new isolated localhost PostgreSQL database | PASS |
| All 23 public tables compared against the source snapshot | PASS: row counts and row-content checksums match |
| Restored database migration plan | PASS: zero forward schema operations |
| `migrate --noinput` against the restored local copy | PASS |
| Application data after local migration rehearsal | PASS: unchanged |

The original archive is stored privately at:

`.private/backups/neon_20261217_131458/neon_before_release.dump`

Verification hashes, snapshot counts, migration plans and restore logs are beside
the archive in `verification.json` and the corresponding log files. This directory
is excluded by `.gitignore`; it contains private database records and must not be
uploaded to the public repository. The restored localhost database is retained
for review; its generated name is recorded in the private verification manifest.

The original archive is intact. The initial local restore rejected Neon-specific
column storage metadata `pg_attver`. For the isolated local copy only, 129 such
schema statements were removed from an exported schema file; row data was then
restored directly from the unchanged archive. Checksums were compared with both
sessions using UTC, since the local server defaults to Asia/Calcutta and timestamp
JSON representations otherwise differ. All 23 source table fingerprints match.

This verifies the actual database snapshot against the proposed replacement
migration, including the already-applied production migration records. Application
rows were unchanged; only allowed Django migration-recorder bookkeeping may
change. This database archive does not include external/uploaded image files.

The previous migration-rehearsal release gate is satisfied for this snapshot.
GitHub push and live deployment still require approval under the user's explicit
instruction. Interactive browser acceptance and post-deployment smoke tests from
the QA report remain pending. A fresh backup should be taken immediately before
an approved release if users have changed data since this snapshot.
