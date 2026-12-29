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
