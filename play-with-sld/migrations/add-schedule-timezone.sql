-- Modelo de runs programados en el dispatcher v2: el cron se evalúa en una
-- zona IANA por schedule. create_all() nunca hace ALTER, así que una BD ya
-- migrada necesita esto una vez; una instalación limpia lo trae del modelo.
--
-- Ejecutar una vez:
--   docker compose exec -T pgdb psql -U root -d restapi -f - < add-schedule-timezone.sql

ALTER TABLE schedules ADD COLUMN IF NOT EXISTS timezone VARCHAR(64) NOT NULL DEFAULT 'UTC';

-- next_run_at pasa a nullable (modelo de runs): una fila enabled con NULL la
-- recupera el pase de self-heal del tick en vez de violar la constraint.
ALTER TABLE schedules ALTER COLUMN next_run_at DROP NOT NULL;
