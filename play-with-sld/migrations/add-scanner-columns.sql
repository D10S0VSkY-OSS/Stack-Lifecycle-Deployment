-- Adds the IaC-scanner columns to scan_results so the table can hold both
-- Cloud-account scans and static IaC scans of a stack.
--
-- create_all() never ALTERs an existing table, so an already-migrated DB needs
-- this once. A clean install gets the columns from the model automatically.
--
-- Run once:
--   docker compose exec -T pgdb psql -U root -d restapi -f - < add-scanner-columns.sql

ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS scanner VARCHAR(20) NOT NULL DEFAULT 'cloud';
ALTER TABLE scan_results ADD COLUMN IF NOT EXISTS target  VARCHAR(150);
