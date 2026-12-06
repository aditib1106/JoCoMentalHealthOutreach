-- 01_prior_and_baselines.sql
-- Purpose: Preliminary numbers for the analytical-formulation update:
--            * the PRIOR (base rate) of the label in our cohort
--            * two commonsense BASELINES, evaluated as precision@100 / recall@100
--              per monthly as_of_date (JCMHC can do ~100 outreaches a month)
-- Author:  Aditi
-- Depends: semantic.bookings (one row per deduped booking, person = entity_id),
--          semantic.jcmhc_services / jcmhc_diagnoses / jcmhc_calls
--
-- FORMULATION (mirrors what the triage config will use)
--   as_of_date : 1st of every month, 2014-01-01 .. 2018-06-01
--                (last date whose 12-month label window ends before data ends 2019-06-30)
--   cohort     : adults released from jail in the month before as_of_date,
--                not back in jail on as_of_date, with >=1 JCMHC record
--                (service, diagnosis or crisis call) dated BEFORE as_of_date
--   label      : booked into jail again within 12 months after as_of_date
--   k          : 100 people per month
--
-- NOTE: built on semantic.bookings, which is keyed by person (entity_id), so a
--   rebooking under a different jail ID (mni_no) for the same person still counts.
--   Everything goes into TEMP tables -- nothing in the shared DB is modified.
--
-- Run:  psql -d johnson_county_ddj_jail_mh2 -f sql/baselines/01_prior_and_baselines.sql

--\timing on

-- ---------------------------------------------------------------------------
-- 1. as_of_dates
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS pg_temp.as_of_dates;
CREATE TEMP TABLE as_of_dates AS
SELECT d::date AS as_of_date
FROM generate_series('2014-01-01'::date, '2018-06-01'::date, interval '1 month') d;

-- ---------------------------------------------------------------------------
-- 2. cohort: one row per (entity_id, as_of_date)
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS pg_temp.cohort;
CREATE TEMP TABLE cohort AS
SELECT DISTINCT a.as_of_date, b.entity_id
FROM as_of_dates a
JOIN semantic.bookings b
  ON b.release_date >= a.as_of_date - interval '1 month'
 AND b.release_date <  a.as_of_date
WHERE b.entity_id IS NOT NULL
  AND extract(year FROM b.release_date) - b.birth_year >= 18              -- adults
  -- not currently incarcerated on as_of_date
  AND NOT EXISTS (
        SELECT 1 FROM semantic.bookings c
        WHERE c.entity_id = b.entity_id
          AND c.booking_date < a.as_of_date
          AND (c.release_date >= a.as_of_date OR c.release_date IS NULL))
  -- mental-health history known BEFORE as_of_date (no leakage)
  AND (   EXISTS (SELECT 1 FROM semantic.jcmhc_services  s WHERE s.entity_id = b.entity_id AND s.svc_date  < a.as_of_date)
       OR EXISTS (SELECT 1 FROM semantic.jcmhc_diagnoses d WHERE d.entity_id = b.entity_id AND d.dx_date   < a.as_of_date)
       OR EXISTS (SELECT 1 FROM semantic.jcmhc_calls     k WHERE k.entity_id = b.entity_id AND k.call_date < a.as_of_date));

CREATE INDEX ON cohort (entity_id, as_of_date);
ANALYZE cohort;

-- ---------------------------------------------------------------------------
-- 3. label + baseline scores
--   B1 prior_bookings_3y : # bookings in the 3 years before as_of_date
--                          (more past bookings -> higher risk)
--   B2 days_to_rebook    : days between the person's latest booking and the
--                          release before it (fast cyclers -> higher risk);
--                          NULL (first-ever booking) ranks last
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS pg_temp.scored;
CREATE TEMP TABLE scored AS
SELECT
    c.as_of_date,
    c.entity_id,
    EXISTS (SELECT 1 FROM semantic.bookings f
            WHERE f.entity_id = c.entity_id
              AND f.booking_date >= c.as_of_date
              AND f.booking_date <  c.as_of_date + interval '12 months') AS label,
    (SELECT count(*) FROM semantic.bookings p
      WHERE p.entity_id = c.entity_id
        AND p.booking_date >= c.as_of_date - interval '3 years'
        AND p.booking_date <  c.as_of_date)                               AS prior_bookings_3y,
    (SELECT lb.booking_date - (SELECT max(r.release_date) FROM semantic.bookings r
                               WHERE r.entity_id = c.entity_id
                                 AND r.release_date <= lb.booking_date
                                 AND r.booking_date <  lb.booking_date)
       FROM (SELECT max(booking_date) AS booking_date FROM semantic.bookings l
             WHERE l.entity_id = c.entity_id AND l.booking_date < c.as_of_date) lb
    )                                                                     AS days_to_rebook,
    md5(c.entity_id::text || c.as_of_date::text)                          AS tiebreak  -- deterministic random tie-break
FROM cohort c;

-- ---------------------------------------------------------------------------
-- 4. rank within each as_of_date and compute precision@100 / recall@100
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS pg_temp.monthly;
CREATE TEMP TABLE monthly AS
WITH ranked AS (
    SELECT s.*,
           row_number() OVER (PARTITION BY as_of_date ORDER BY prior_bookings_3y DESC, tiebreak)          AS rk_b1,
           row_number() OVER (PARTITION BY as_of_date ORDER BY days_to_rebook ASC NULLS LAST, tiebreak)   AS rk_b2
    FROM scored s
)
SELECT
    as_of_date,
    count(*)                                              AS cohort_size,
    sum(label::int)                                       AS positives,
    avg(label::int)                                       AS prior,
    avg(label::int) FILTER (WHERE rk_b1 <= 100)           AS b1_precision_at_100,
    avg(label::int) FILTER (WHERE rk_b2 <= 100)           AS b2_precision_at_100,
    sum(label::int) FILTER (WHERE rk_b1 <= 100)::numeric / nullif(sum(label::int), 0) AS b1_recall_at_100,
    sum(label::int) FILTER (WHERE rk_b2 <= 100)::numeric / nullif(sum(label::int), 0) AS b2_recall_at_100
FROM ranked
GROUP BY as_of_date;

-- ---------------------------------------------------------------------------
-- 5. results
-- ---------------------------------------------------------------------------
\echo '=== Overall (mean across monthly as_of_dates) ==='
SELECT count(*)                                  AS n_as_of_dates,
       round(avg(cohort_size))                   AS avg_cohort_size,
       round(avg(prior), 3)                      AS prior,
       round(avg(b1_precision_at_100), 3)        AS b1_prior_bookings_p100,
       round(avg(b2_precision_at_100), 3)        AS b2_fast_cycler_p100,
       round(avg(b1_recall_at_100), 3)           AS b1_recall100,
       round(avg(b2_recall_at_100), 3)           AS b2_recall100
FROM monthly;

\echo '=== By year ==='
SELECT extract(year FROM as_of_date)::int        AS year,
       round(avg(cohort_size))                   AS avg_cohort_size,
       round(avg(prior), 3)                      AS prior,
       round(avg(b1_precision_at_100), 3)        AS b1_p100,
       round(avg(b2_precision_at_100), 3)        AS b2_p100,
       round(avg(b1_recall_at_100), 3)           AS b1_r100,
       round(avg(b2_recall_at_100), 3)           AS b2_r100
FROM monthly
GROUP BY 1 ORDER BY 1;
