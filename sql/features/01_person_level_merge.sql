-- 01_person_level_merge.sql
-- Purpose: build one final merged table, one row per person (joid), pulling together
-- every linked source explored so far: jail bookings, MHC services/diagnoses/admissions,
-- LSI-R, MEDACT ambulance runs, PD arrests, MCRT crisis contacts.
--
-- This is a person-level SUMMARY merge (counts/flags/dates), not yet a cohort-month feature
-- table for modeling -- it answers "what do we know about this person, across every system?"
-- and is a starting point for the actual feature-engineering pass later.
--
-- Run: psql -h database.mlpolicylab.dssg.io -U <you> -d johnson_county_ddj_jail_mh2 -f 01_person_level_merge.sql
-- or paste into DBeaver/SQLTools as one script execution.

\timing on
SET enable_nestloop = off;

DROP TABLE IF EXISTS final_merged_table;

CREATE TEMP TABLE final_merged_table AS
WITH
-- ============================================================
-- Crosswalk: local ID -> joid, one CTE per source system
-- ============================================================
-- DISTINCT is required here: raw.jocojococlient has duplicate (source, sourceid, joid) rows,
-- which otherwise fan out every downstream join (confirmed by testing -- omitting DISTINCT
-- inflated the final merged table from ~250k to 2M+ rows).
--
-- raw.jocojococlient.source has exactly 7 values (checked): jocoAIMSBookings.CFN,
-- jocoJCDHEEncounter.Patient_no, jocoJCMHCDemographics.PATID, jocoJIMSNameIndex.MNI_NO_0,
-- jocoKDOCDemographics.DOCNum, jocoMEDACTIncidents.RcdID, jocoPDArrests.NAME_ID.
-- LSI-R and pretrial assessment have NO entry here at all -- see the LSI-R bridge below,
-- and the pretrial note further down (no working bridge found for pretrial).
jail_map AS MATERIALIZED (
  SELECT DISTINCT sourceid::integer AS local_id, joid
  FROM raw.jocojococlient
  WHERE source = 'jocoJIMSNameIndex.MNI_NO_0'
),
mhc_map AS MATERIALIZED (
  SELECT DISTINCT sourceid::integer AS local_id, joid
  FROM raw.jocojococlient
  WHERE source = 'jocoJCMHCDemographics.PATID'
),
pd_map AS MATERIALIZED (
  -- sourceid is populated directly here (unlike MEDACT below) and matches
  -- cleaned.jocopdarrests.name_identifier (cast to text).
  SELECT DISTINCT sourceid AS local_id, joid
  FROM raw.jocojococlient
  WHERE source = 'jocoPDArrests.NAME_ID'
),
medact_map AS MATERIALIZED (
  -- sourceid is blank for MEDACT; hash_sourceid (bytea) is the real key, and it matches
  -- raw.jocomedactincidents.hash_rcdid (also bytea) directly -- no cast needed.
  SELECT DISTINCT hash_sourceid AS local_id, joid
  FROM raw.jocojococlient
  WHERE source = 'jocoMEDACTIncidents.RcdID'
),

-- ============================================================
-- LSI-R bridge (no direct crosswalk entry -- resolved via case number instead)
-- ============================================================
-- Tested and confirmed: raw.jocojimslsirdata.hash_case_no_0 is populated for only 71 of
-- 27,230 rows (0.3%, unusable). But raw.jocojimslsirdata.hash_case_no_71 is populated for
-- 26,916 rows (99%) and matches raw.jocojimscasedata.hash_case_no_0, which carries mni_id_72
-- (text) -- i.e. the same mni_no used everywhere else. This resolves 18,320 distinct people.
lsir_bridge AS MATERIALIZED (
  -- raw.lsir_no_0 matches cleaned.jocojimslsirdata.lsir_no directly (checked).
  SELECT DISTINCT l.lsir_no_0 AS lsir_no, cd.mni_id_72::integer AS mni_no
  FROM raw.jocojimslsirdata l
  JOIN raw.jocojimscasedata cd ON cd.hash_case_no_0 = l.hash_case_no_71
  WHERE l.hash_case_no_71 IS NOT NULL AND l.hash_case_no_71 <> ''
    AND l.lsir_no_0 IS NOT NULL AND l.lsir_no_0 <> ''
    AND cd.mni_id_72 ~ '^\d+$'
),

-- ============================================================
-- Per-source aggregates, keyed on each system's own local ID
-- ============================================================
jail_agg AS MATERIALIZED (
  SELECT
    mni_no AS local_id,
    COUNT(DISTINCT booking_no)               AS n_bookings,
    MIN(booking_date)                        AS first_booking_date,
    MAX(booking_date)                        AS last_booking_date,
    MAX(mhs_total)                           AS max_mhs_total,
    BOOL_OR(bjmhs_referred = 1)              AS ever_bjmhs_referred,
    MAX(age)                                 AS latest_age,
    MAX(sex)                                 AS sex,
    MAX(race)                                AS race
  FROM cleaned.jocojimsinmatedata
  WHERE mni_no IS NOT NULL
  GROUP BY mni_no
),
mhc_svc_agg AS MATERIALIZED (
  SELECT
    patid AS local_id,
    COUNT(*)              AS n_mhc_services,
    MIN(svc_date)          AS first_mhc_service_date,
    MAX(svc_date)          AS last_mhc_service_date
  FROM cleaned.jocojcmhcservices
  WHERE patid IS NOT NULL AND svc_date <> '1980-12-14'  -- drop known placeholder date
  GROUP BY patid
),
mhc_dx_agg AS MATERIALIZED (
  SELECT
    patid AS local_id,
    COUNT(*)                                                           AS n_diagnoses,
    MAX(diagnosis_dsm5_classification) FILTER (WHERE diagnosis_dsm5_classification IS NOT NULL) AS sample_dx_category
  FROM cleaned.jocojcmhcdiagnoses
  WHERE patid IS NOT NULL
  GROUP BY patid
),
mhc_admit_agg AS MATERIALIZED (
  SELECT patid AS local_id, COUNT(*) AS n_admissions
  FROM cleaned.jocojcmhcadmissions WHERE patid IS NOT NULL GROUP BY patid
),
mhc_discharge_agg AS MATERIALIZED (
  SELECT patid AS local_id, COUNT(*) AS n_discharges, MAX(dschg_date) AS last_discharge_date
  FROM cleaned.jocojcmhcdischarges WHERE patid IS NOT NULL GROUP BY patid
),
lsir_agg AS MATERIALIZED (
  SELECT
    lb.mni_no AS local_id,
    COUNT(*) AS n_lsir_assessments,
    MAX(l.assessment_date) AS last_lsir_date,
    MAX(l.total_score) AS max_lsir_score,
    -- JoCo's own MH-need definition: 1 on any of ans_37-50, or 0 on ans_39/40
    BOOL_OR(
      l.ans_37=1 OR l.ans_38=1 OR l.ans_39=1 OR l.ans_40=1 OR l.ans_41=1 OR l.ans_42=1
      OR l.ans_43=1 OR l.ans_44=1 OR l.ans_45=1 OR l.ans_46=1 OR l.ans_47=1 OR l.ans_48=1
      OR l.ans_49=1 OR l.ans_50=1 OR l.ans_39=0 OR l.ans_40=0
    ) AS ever_lsir_mh_need
  FROM cleaned.jocojimslsirdata l
  JOIN lsir_bridge lb ON lb.lsir_no = l.lsir_no
  GROUP BY lb.mni_no
),
-- MEDACT has no separate aggregate step here: unlike mni_no/patid/name_identifier
-- (person-level keys), hash_rcdid identifies a single INCIDENT, not a person -- the same
-- person's incidents each get their own hash_rcdid and their own crosswalk row. So MEDACT
-- has to be joined to the crosswalk first, then aggregated by joid directly (see
-- medact_by_joid below), rather than pre-aggregated by local_id like the other sources.
pd_agg AS MATERIALIZED (
  SELECT
    name_identifier::text AS local_id,
    COUNT(*)         AS n_pd_arrests,
    MAX(date_arr)    AS last_arrest_date
  FROM cleaned.jocopdarrests
  WHERE name_identifier IS NOT NULL
  GROUP BY name_identifier
),
mcrt_agg AS MATERIALIZED (
  SELECT
    mni_13::integer AS local_id,
    COUNT(*)               AS n_mcrt_contacts,
    MAX(final_dispo_33)    AS last_mcrt_disposition
  FROM raw.jocojimsmnhdata
  WHERE mni_13 IS NOT NULL AND mni_13 ~ '^\d+$'
  GROUP BY mni_13::integer
),

-- ============================================================
-- Resolve every source to joid
-- ============================================================
jail_by_joid AS MATERIALIZED (
  SELECT jm.joid, j.* FROM jail_agg j JOIN jail_map jm ON jm.local_id = j.local_id
),
mhc_svc_by_joid AS MATERIALIZED (
  SELECT mm.joid, m.* FROM mhc_svc_agg m JOIN mhc_map mm ON mm.local_id = m.local_id
),
mhc_dx_by_joid AS MATERIALIZED (
  SELECT mm.joid, m.* FROM mhc_dx_agg m JOIN mhc_map mm ON mm.local_id = m.local_id
),
mhc_admit_by_joid AS MATERIALIZED (
  SELECT mm.joid, m.* FROM mhc_admit_agg m JOIN mhc_map mm ON mm.local_id = m.local_id
),
mhc_discharge_by_joid AS MATERIALIZED (
  SELECT mm.joid, m.* FROM mhc_discharge_agg m JOIN mhc_map mm ON mm.local_id = m.local_id
),
lsir_by_joid AS MATERIALIZED (
  SELECT jm.joid, l.* FROM lsir_agg l JOIN jail_map jm ON jm.local_id = l.local_id
),
medact_by_joid AS MATERIALIZED (
  -- Joined to the crosswalk at the incident level first (fixing the duplicate-row issue
  -- with COUNT(DISTINCT hash_rcdid), same pattern as jail bookings), then grouped by joid.
  SELECT
    mm.joid,
    COUNT(DISTINCT m.hash_rcdid)                                      AS n_medact_incidents,
    BOOL_OR(m.clientpriimpression ILIKE '%BEHAVIORAL%' OR m.clientpriimpression ILIKE '%PSYCH%') AS ever_behavioral_incident,
    MAX(m.incidentdate)                                               AS last_medact_incident_date
  FROM raw.jocomedactincidents m
  JOIN medact_map mm ON mm.local_id = m.hash_rcdid
  GROUP BY mm.joid
),
pd_by_joid AS MATERIALIZED (
  SELECT pm.joid, p.* FROM pd_agg p JOIN pd_map pm ON pm.local_id = p.local_id
),
mcrt_by_joid AS MATERIALIZED (
  SELECT jm.joid, m.* FROM mcrt_agg m JOIN jail_map jm ON jm.local_id = m.local_id
)
-- Pretrial assessment (cleaned.jocojimspretrialassessdata): hash_pta_no_0 is fully populated
-- (24,335/24,335) but does not appear as a case-number-style key anywhere else in the raw
-- schema (checked every raw table for a matching column name) and has no crosswalk entry.
-- No working bridge found -- left OUT of this merge. [TODO: ask instructor/TA whether PTA
-- records carry an undocumented FK, e.g. a case or booking number outside hash_pta_no_0.]

-- ============================================================
-- Final merge: one row per joid seen in jail OR MHC (our two core, well-linked systems)
-- ============================================================
SELECT
  COALESCE(j.joid, s.joid) AS joid,

  -- jail
  COALESCE(j.n_bookings, 0)          AS n_bookings,
  j.first_booking_date,
  j.last_booking_date,
  COALESCE(j.ever_bjmhs_referred, FALSE) AS ever_bjmhs_referred,
  j.max_mhs_total,
  j.latest_age,
  j.sex,
  j.race,

  -- MHC
  COALESCE(s.n_mhc_services, 0)      AS n_mhc_services,
  s.first_mhc_service_date,
  s.last_mhc_service_date,
  COALESCE(d.n_diagnoses, 0)         AS n_diagnoses,
  d.sample_dx_category,
  COALESCE(a.n_admissions, 0)        AS n_admissions,
  COALESCE(dis.n_discharges, 0)      AS n_discharges,
  dis.last_discharge_date,

  -- LSI-R (joined via jail's mni_no crosswalk, through the case-number bridge above)
  COALESCE(l.n_lsir_assessments, 0)  AS n_lsir_assessments,
  l.last_lsir_date,
  l.max_lsir_score,
  COALESCE(l.ever_lsir_mh_need, FALSE) AS ever_lsir_mh_need,

  -- MEDACT ambulance runs
  COALESCE(me.n_medact_incidents, 0) AS n_medact_incidents,
  COALESCE(me.ever_behavioral_incident, FALSE) AS ever_behavioral_medact_incident,
  me.last_medact_incident_date,

  -- PD arrests
  COALESCE(p.n_pd_arrests, 0)        AS n_pd_arrests,
  p.last_arrest_date,

  -- MCRT crisis-team contacts
  COALESCE(mc.n_mcrt_contacts, 0)    AS n_mcrt_contacts,
  mc.last_mcrt_disposition,

  -- derived: known to both jail and MHC systems?
  (j.joid IS NOT NULL AND s.joid IS NOT NULL) AS known_to_both_systems

FROM jail_by_joid j
FULL OUTER JOIN mhc_svc_by_joid s ON s.joid = j.joid
LEFT JOIN mhc_dx_by_joid d          ON d.joid = COALESCE(j.joid, s.joid)
LEFT JOIN mhc_admit_by_joid a       ON a.joid = COALESCE(j.joid, s.joid)
LEFT JOIN mhc_discharge_by_joid dis ON dis.joid = COALESCE(j.joid, s.joid)
LEFT JOIN lsir_by_joid l            ON l.joid = COALESCE(j.joid, s.joid)
LEFT JOIN medact_by_joid me         ON me.joid = COALESCE(j.joid, s.joid)
LEFT JOIN pd_by_joid p              ON p.joid = COALESCE(j.joid, s.joid)
LEFT JOIN mcrt_by_joid mc           ON mc.joid = COALESCE(j.joid, s.joid);

-- Sanity checks
SELECT COUNT(*) AS total_people_in_merged_table FROM final_merged_table;
SELECT COUNT(*) FILTER (WHERE known_to_both_systems) AS known_to_both FROM final_merged_table;
SELECT COUNT(*) FILTER (WHERE n_bookings > 0) AS has_jail_history FROM final_merged_table;
SELECT COUNT(*) FILTER (WHERE n_mhc_services > 0) AS has_mhc_history FROM final_merged_table;
SELECT COUNT(*) FILTER (WHERE n_lsir_assessments > 0) AS has_lsir_history FROM final_merged_table;
SELECT COUNT(*) FILTER (WHERE n_medact_incidents > 0) AS has_medact_history FROM final_merged_table;
SELECT COUNT(*) FILTER (WHERE n_pd_arrests > 0) AS has_pd_history FROM final_merged_table;

-- Preview
SELECT * FROM final_merged_table LIMIT 20;
