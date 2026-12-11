-- Run with psql -XqAt -v ON_ERROR_STOP=1 on quiesced source and destination.
-- Output contains hashes, counts, and sequence positions, never individual rows.
\set ON_ERROR_STOP on
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL search_path = pg_catalog;
-- An incomplete view of protected rows is not valid evidence of a match.
SET LOCAL row_security = off;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL DateStyle = 'ISO, YMD';
SET LOCAL IntervalStyle = 'iso_8601';
SET LOCAL bytea_output = 'hex';
SET LOCAL extra_float_digits = 3;
-- Do not let two empty or unrelated databases pass as a successful transfer.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM public.assets_asset)
       OR NOT EXISTS (SELECT 1 FROM public.sources_source) THEN
        RAISE EXCEPTION 'No asset or source data in the selected database';
    END IF;
END $$;
SELECT format(
    $query$SELECT %L, count(*), encode(sha256(convert_to(
      coalesce(string_agg(digest, '' ORDER BY digest COLLATE "C"), ''), 'UTF8')), 'hex')
      FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest
            FROM ONLY %I.%I t) AS fingerprints$query$,
    'table:' || c.relname, n.nspname, c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
ORDER BY c.relname COLLATE "C"
\gexec
SELECT format('SELECT %L, last_value, is_called FROM %I.%I',
              'sequence:' || c.relname, n.nspname, c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'S'
ORDER BY c.relname COLLATE "C"
\gexec
COMMIT;
