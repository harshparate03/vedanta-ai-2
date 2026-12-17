# SQLite notification-cleanup repair (BUG-009)

The historical `0014_remove_adminnotificationreceipt_user_and_more` removes
`AdminNotificationReceipt.user` before deleting that table. Its unique constraint
still references `user`. SQLite rebuilds the table during RemoveField and raises
`FieldDoesNotExist`. PostgreSQL did not require that SQLite rebuild.

## Repair

The historical file is unchanged. The new
`0014_sqlite_safe_notification_cleanup` declares `replaces` for that single
migration. It directly deletes the obsolete receipt model instead of first
removing its constrained field. The final project state is equivalent. The other
field/model removals are preserved.

- Fresh databases: Django chooses the replacement and can build the full schema.
- Existing databases with original 0014 applied: Django recognizes the replacement
  as applied; there are no new schema operations for this repair. Django can record
  replacement bookkeeping on a later migrate. Do not fake/unapply existing migrations.
- A failed SQLite 0014 should have rolled back atomically. Check its schema and
  migration recorder on a restored copy before retrying. Partial or manually
  altered schemas require individual review, not an automatic fake migration.

## Verification and deployment gate

Regression tests build a fresh in-memory SQLite schema, simulate an already-applied
original migration with no forward plan, and exercise the existing legacy
treatment/severity migration preservation test through the replacement node.
Full suites also run against an isolated local PostgreSQL test database.

Before an approved production release, back up and restore the target database
into an isolated staging database, run `showmigrations` and `migrate --plan`, and
verify the actual deployed migration records. Confirm no unexpected operations
or data differences. A production snapshot was not accessed for this change.
Do not remove the original migration or rewrite downstream dependencies.

No production migrations have been run by this review.
