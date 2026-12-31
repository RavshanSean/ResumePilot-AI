# PostgreSQL operation

PostgreSQL is the intended production database. The repository includes
migration, reconciliation, permission and workflow scripts in
backend/scripts. Older SQLite data should be preserved until migration and
recovery have been verified.

## Migration acceptance

1. Produce a consistent source snapshot while controlling application writes.
2. Back up the source and verify that the backup can be restored.
3. Create and migrate a separate destination using a privileged migration
   identity, not the application's ordinary restricted database role.
4. Compare record inventories, critical row contents and business balances.
   Identify differences explicitly rather than blindly importing over
   existing customer records.
5. Verify sessions, support records, credit settlement, application health
   and database permissions before declaring the cutover successful.

Use the existing runtime configuration and migration scripts; never
recreate a live database casually. A rehearsal is not authority to overwrite
production. Keep the old backup protected and record the exact recovery
point. Once new transactions exist on the destination, rolling back to an
older database can lose those transactions and requires reconciliation.

## Deployed preview and backup identities

The preview uses PostgreSQL rather than the local SQLite development
runtime. A controlled migration, health query and authenticated candidate
workflow were verified. The application login is restricted; the schema
ownership role does not permit interactive login.

Database backup tooling written for local rehearsal must not assume the
old owner can log in on the server. Use an explicitly authorized
administrative backup identity for the logical dump and role definitions;
do not enable login on the ownership role or elevate the application user
to repair a backup command.

Restore schema, ownership and grants into a disposable database first.
The verified preview recovery used a separate PostgreSQL instance and
confirmed 37 application tables. Production load, concurrency and recovery
after further schema changes remain acceptance work.
