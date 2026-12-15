-- Post-migration fix-ups to run AFTER pgloader copies MySQL -> PostgreSQL.
--
-- Why this is needed: on a FRESH/empty PostgreSQL, Celery's SQLAlchemy result
-- backend creates its own tables (celery_taskmeta, celery_tasksetmeta) AND the
-- sequences it uses for their integer PKs on first use. But when we migrate with
-- pgloader, the tables already exist (copied from MySQL), so Celery does NOT
-- recreate them — and pgloader does not bring Celery's expected sequences. The
-- result: every task-result INSERT fails with
--     relation "task_id_sequence" does not exist
-- and tasks appear stuck in PENDING forever. This script creates the two
-- sequences Celery expects and points the id columns at them.
--
-- Run once after pgloader:
--   docker compose exec -T pgdb psql -U root -d restapi -f - < postgres-post-migrate.sql
-- (Not needed for a clean deploy with no pgloader — Celery makes them itself.)

CREATE SEQUENCE IF NOT EXISTS task_id_sequence;
CREATE SEQUENCE IF NOT EXISTS taskset_id_sequence;

-- Start past the highest migrated id so new rows don't collide.
SELECT setval('task_id_sequence',    COALESCE((SELECT MAX(id) FROM celery_taskmeta), 0) + 1, false);
SELECT setval('taskset_id_sequence', COALESCE((SELECT MAX(id) FROM celery_tasksetmeta), 0) + 1, false);

ALTER TABLE celery_taskmeta    ALTER COLUMN id SET DEFAULT nextval('task_id_sequence');
ALTER TABLE celery_tasksetmeta ALTER COLUMN id SET DEFAULT nextval('taskset_id_sequence');
