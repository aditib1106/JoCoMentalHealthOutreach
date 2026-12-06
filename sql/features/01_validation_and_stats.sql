-- 01_validation_and_stats.sql
-- Purpose: Validate the cohort views and produce the descriptive numbers the
--          proposal needs. All read-only, all aggregate output (safe to export).
-- Author:  Afaq
-- Depends: person_crosswalk_long, release_events, release_events_final

-- ---------------------------------------------------------------------------
-- 1. Does the JIMS join drop people unexpectedly? (crosswalk vs cohort)
--    VERIFIED: 594,657 vs 173,083 -- the gap is legitimate (see funnel below).
-- ---------------------------------------------------------------------------
SELECT
  (SELECT COUNT(DISTINCT joid) FROM person_crosswalk_long WHERE system='jims') AS jims_in_xwalk,
  (SELECT COUNT(DISTINCT joid) FROM release_events)                            AS jims_in_releases;

-- ---------------------------------------------------------------------------
-- 2. Funnel decomposition -- proves the drop is filters, not a broken join.
--    VERIFIED: 594,657 -> 173,376 -> 173,176 -> 173,175 -> 173,083
-- ---------------------------------------------------------------------------
SELECT
  (SELECT COUNT(DISTINCT joid) FROM person_crosswalk_long WHERE system='jims') AS step0_jims_xwalk,
  (SELECT COUNT(DISTINCT x.joid)
     FROM person_crosswalk_long x
     JOIN cleaned.jocojimsinmatedata j ON x.system='jims' AND x.sourceid::int = j.mni_no)
                                                                               AS step1_has_inmate_row,
  (SELECT COUNT(DISTINCT x.joid)
     FROM person_crosswalk_long x
     JOIN cleaned.jocojimsinmatedata j ON x.system='jims' AND x.sourceid::int = j.mni_no
     WHERE j.release_date IS NOT NULL)                                         AS step2_has_release,
  (SELECT COUNT(DISTINCT x.joid)
     FROM person_crosswalk_long x
     JOIN cleaned.jocojimsinmatedata j ON x.system='jims' AND x.sourceid::int = j.mni_no
     WHERE j.release_date IS NOT NULL AND j.date_of_birth IS NOT NULL)         AS step3_has_dob,
  (SELECT COUNT(DISTINCT joid) FROM release_events)                           AS step4_adult;

-- ---------------------------------------------------------------------------
-- 3. Label base rate (only where the 12-month window is fully observable).
--    CORRECTED 2026-09-16: 38.42% over 411,139 events (was 822,278 -- that
--    count was 2x too high due to a row-duplication bug in release_events,
--    now fixed in 00_cohort_and_label.sql; see sql/mapping/README.md "Fix
--    applied". The rate itself (38.42%) was already correct -- only the
--    raw event count was inflated. This file needs no code change, but its
--    output will only reflect the corrected number once Afaq re-runs the
--    fixed 01_person_crosswalk.sql / 00_cohort_and_label.sql (he owns those
--    views, so abagwe can't apply the fix directly in the shared DB).
-- ---------------------------------------------------------------------------
SELECT
  COUNT(*)                 AS n_observable,
  AVG(rebooked_12mo::int)  AS base_rate_12mo
FROM release_events_final
WHERE release_date <= '2018-06-01';

-- ---------------------------------------------------------------------------
-- 4. Monthly volume of the MH-history cohort vs the 100/month capacity.
--    FAST version: pre-collapse MH joids, then hash-join (the correlated
--    EXISTS version was too slow over 856k rows).
--    CORRECTED 2026-09-16: ~416/month average over 2013-01..2018-06 (27,043
--    releases / ~65 months), not ~832/month -- same row-duplication bug as
--    #3 above. This number feeds directly into the capacity-vs-cohort-size
--    discussion in the proposal (100/month contact limit vs. cohort size),
--    so the pre-fix ~832/month figure would have made the eligible
--    population look 2x too large relative to capacity.
-- ---------------------------------------------------------------------------
WITH mh_joids AS (
    SELECT DISTINCT joid FROM person_crosswalk_long WHERE system = 'jcmhc'
)
SELECT DATE_TRUNC('month', r.release_date) AS month, COUNT(*) AS mh_releases
FROM release_events r
JOIN mh_joids m ON m.joid = r.joid
WHERE r.release_date BETWEEN '2013-01-01' AND '2018-06-01'
GROUP BY 1
ORDER BY 1;

-- ---------------------------------------------------------------------------
-- 5. Base rate WITHIN the MH cohort (compare to the 38.4% overall).
--    Tells us whether MH-history releases rebook at a different rate.
-- ---------------------------------------------------------------------------
SELECT
  COUNT(*)                AS n_observable_mh,
  AVG(rebooked_12mo::int) AS base_rate_12mo_mh
FROM release_events_final
WHERE has_mh_history
  AND release_date <= '2018-06-01';
