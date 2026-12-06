-- 01_person_crosswalk.sql
-- Purpose: The canonical person-level crosswalk. ONE row per (joid, system, id).
--          Every downstream join to another source system goes through this.
-- Author:  Afaq
-- Depends: raw.jocojococlient
-- Rebuild: only if raw.jocojococlient changes.
--
-- WHY LONG-FORM (and not one wide row per person):
--   raw.jocojococlient is many-to-many -- a single joid can map to several
--   patids / mni_nos (verified in 01_crosswalk_diagnostics.sql, query D).
--   A wide "MAX(sourceid) FILTER (...)" view silently keeps ONE id and drops
--   the rest, so a person's records under the discarded ids vanish. Long-form
--   preserves every (joid, system, id) triple, so feature queries can
--   aggregate across ALL of a person's ids. Join it once PER system, each with
--   its own alias, always on the shared joid.
--
-- FIX (2026-09-16, verified against the live DB): raw.jocojococlient ALSO has
-- literal exact-duplicate (source, sourceid, joid) rows -- a separate issue
-- from the genuine many-to-many case above. Checked directly:
--   jocoJCMHCDemographics.PATID : 170,683 rows but only 112,037 distinct
--     (source, sourceid, joid) triples -- ~34% exact duplicates.
--   jocoJIMSNameIndex.MNI_NO_0  : 623,876 rows = 623,876 distinct triples
--     (clean, no duplicates on this one source).
-- Without DISTINCT here, any query using person_crosswalk_long that isn't
-- dedup-immune (e.g. EXISTS(...), which has_mh_history in
-- 00_cohort_and_label.sql already uses safely) will silently double-count
-- for JCMHC-linked people -- e.g. a future "count of MHC contacts per
-- person" feature joined straight through this view. Since this docstring
-- says every downstream join goes through this view, fixing it here once is
-- safer than trusting every future query to add DISTINCT itself.

CREATE OR REPLACE VIEW person_crosswalk_long AS
SELECT DISTINCT
    joid,
    CASE source
        WHEN 'jocoJCMHCDemographics.PATID'   THEN 'jcmhc'   -- Mental Health Center
        WHEN 'jocoJIMSNameIndex.MNI_NO_0'    THEN 'jims'    -- county jail
        WHEN 'jocoPDArrests.NAME_ID'         THEN 'pd'      -- police arrests
        WHEN 'jocoJCDHEEncounter.Patient_no' THEN 'jcdhe'   -- health & environment
        WHEN 'jocoMEDACTIncidents.RcdID'     THEN 'medact'  -- EMS / ambulance
        WHEN 'jocoAIMSBookings.CFN'          THEN 'aims'    -- (secondary booking sys)
        WHEN 'jocoKDOCDemographics.DOCNum'   THEN 'kdoc'    -- KS Dept of Corrections
    END AS system,
    sourceid::text AS sourceid          -- keep as text; cast per-join as needed
FROM raw.jocojococlient
WHERE source IN (
    'jocoJCMHCDemographics.PATID',
    'jocoJIMSNameIndex.MNI_NO_0',
    'jocoPDArrests.NAME_ID',
    'jocoJCDHEEncounter.Patient_no',
    'jocoMEDACTIncidents.RcdID',
    'jocoAIMSBookings.CFN',
    'jocoKDOCDemographics.DOCNum'
);
