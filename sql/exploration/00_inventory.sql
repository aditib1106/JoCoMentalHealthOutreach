-- 00_inventory.sql
-- Purpose: One-time inventory of schemas, tables, columns, and the crosswalk.
--          Nothing here creates objects; these are read-only diagnostics.
-- Author:  Afaq
-- Run:     DBeaver. Outputs are schema/counts only (no PII) and safe to export.

-- ---------------------------------------------------------------------------
-- 1. Which metadata schemas exist? (These hold row_counts tables.)
-- ---------------------------------------------------------------------------
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema IN ('_metadata', 'cleaned_metadata', 'raw_metadata')
ORDER BY table_schema, table_name;

-- ---------------------------------------------------------------------------
-- 2. All tables in the two schemas we work from.
-- ---------------------------------------------------------------------------
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema IN ('cleaned', 'raw')
ORDER BY table_schema, table_name;

-- ---------------------------------------------------------------------------
-- 3. Every column in every cleaned table (export this to scan for
--    id columns, date columns, and label/feature candidates).
-- ---------------------------------------------------------------------------
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'cleaned'
ORDER BY table_name, ordinal_position;

-- ---------------------------------------------------------------------------
-- 4. Row counts per table (handy for the proposal's descriptive stats).
-- ---------------------------------------------------------------------------
SELECT * FROM cleaned_metadata.row_counts ORDER BY table_name;
SELECT * FROM raw_metadata.row_counts    ORDER BY table_name;
