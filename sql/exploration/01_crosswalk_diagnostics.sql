-- 01_crosswalk_diagnostics.sql
-- Purpose: Understand raw.jocojococlient (the person crosswalk) BEFORE building
--          any view on top of it. All read-only. Safe to export (counts only).
-- Author:  Afaq
-- Key findings (2026-09-14) recorded inline so future-us doesn't re-derive them.

-- ---------------------------------------------------------------------------
-- A. Which source systems exist, and how many rows / people in each?
--    FINDING: 7 named source systems. Source codes are strings shaped like
--    "<table>.<column>", e.g. 'jocoJIMSNameIndex.MNI_NO_0' -- NOT integers.
--       jocoJIMSNameIndex.MNI_NO_0     623,876 rows / 594,657 people
--       jocoMEDACTIncidents.RcdID      308,452 / 178,706   (EMS IS linkable)
--       jocoJCMHCDemographics.PATID    170,683 / 111,262
--       jocoJCDHEEncounter.Patient_no  163,901 / 163,824
--       jocoPDArrests.NAME_ID           68,966 /  65,639
--       jocoAIMSBookings.CFN            24,146 /  24,128
--       jocoKDOCDemographics.DOCNum      4,742 /   4,507
-- ---------------------------------------------------------------------------
SELECT source, COUNT(*) AS rows, COUNT(DISTINCT joid) AS people
FROM raw.jocojococlient
GROUP BY source
ORDER BY rows DESC;

-- ---------------------------------------------------------------------------
-- B. sourceid format per source (length range only, no values).
--    FINDING: JIMS ids vary 6-9 chars -> possible zero-padding. We compare by
--    casting sourceid::int DOWN to integer (safe), never padding mni_no up.
-- ---------------------------------------------------------------------------
SELECT source,
       MIN(LENGTH(sourceid::text)) AS min_len,
       MAX(LENGTH(sourceid::text)) AS max_len,
       COUNT(*) AS rows
FROM raw.jocojococlient
GROUP BY source
ORDER BY rows DESC;

-- ---------------------------------------------------------------------------
-- C. How many crosswalk rows have NO source?
--    FINDING: ~19.3M of 20.6M rows have source IS NULL (internal linkage rows).
--    Only ~1.36M rows carry one of the 7 named sources. Our WHERE source IN (...)
--    filter correctly ignores the NULLs. Do NOT SELECT * this table into pandas.
-- ---------------------------------------------------------------------------
SELECT source IS NULL AS null_source, COUNT(*) AS rows
FROM raw.jocojococlient
GROUP BY null_source;

-- ---------------------------------------------------------------------------
-- D. Is the mapping many-to-many? (Can one joid have several patids/mni_nos?)
--    FINDING: YES. Many joids map to 2-3 JCMHC patids. This is why we must use
--    the LONG-form crosswalk (below) and never flatten with MAX().
-- ---------------------------------------------------------------------------
SELECT source, joid, COUNT(*) AS n
FROM raw.jocojococlient
WHERE source IN ('jocoJCMHCDemographics.PATID', 'jocoJIMSNameIndex.MNI_NO_0')
GROUP BY source, joid
HAVING COUNT(*) > 1
LIMIT 20;

-- ---------------------------------------------------------------------------
-- E. Overlap: how many people are in BOTH JCMHC and JIMS?
--    FINDING: both=51,422 | jcmhc_only=59,840 | jims_only=543,235.
--    46% of everyone ever in JCMHC has also been in county jail -> the
--    motivating statistic for the whole project.
-- ---------------------------------------------------------------------------
SELECT
    COUNT(*) FILTER (WHERE in_jcmhc AND in_jims)     AS both,
    COUNT(*) FILTER (WHERE in_jcmhc AND NOT in_jims) AS jcmhc_only,
    COUNT(*) FILTER (WHERE in_jims AND NOT in_jcmhc) AS jims_only
FROM (
    SELECT joid,
           BOOL_OR(source = 'jocoJCMHCDemographics.PATID') AS in_jcmhc,
           BOOL_OR(source = 'jocoJIMSNameIndex.MNI_NO_0')  AS in_jims
    FROM raw.jocojococlient
    WHERE source IN ('jocoJCMHCDemographics.PATID', 'jocoJIMSNameIndex.MNI_NO_0')
    GROUP BY joid
) t;
