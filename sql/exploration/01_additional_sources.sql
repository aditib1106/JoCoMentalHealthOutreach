-- 01_additional_sources.sql
-- Purpose: descriptive stats on linked sources beyond jail bookings + MHC services
-- (LSI-R, pretrial assessment, MEDACT, PD arrests, MHC diagnoses/admissions/discharges),
-- to check what else is usable for the proposal's Data section.
-- Run: DBeaver / SQLTools / psql -f, one query at a time or as a full script.

--timing on

-- ============================================================
-- LSI-R risk/needs inventory
-- ============================================================

-- Totals + date range
SELECT COUNT(*) rows, COUNT(DISTINCT lsir_no) distinct_ids,
       MIN(assessment_date), MAX(assessment_date)
FROM cleaned.jocojimslsirdata;

-- MH-need flag per JoCo's own logic (1 on ans_37-50, or 0 on ans_39/40)
SELECT COUNT(*) FILTER (
  WHERE ans_37=1 OR ans_38=1 OR ans_39=1 OR ans_40=1 OR ans_41=1 OR ans_42=1 OR ans_43=1
     OR ans_44=1 OR ans_45=1 OR ans_46=1 OR ans_47=1 OR ans_48=1 OR ans_49=1 OR ans_50=1
     OR ans_39=0 OR ans_40=0
) AS mh_need_flagged, COUNT(*) AS total
FROM cleaned.jocojimslsirdata;

-- ============================================================
-- Pretrial assessment
-- ============================================================

SELECT COUNT(*) rows, MIN(create_date), MAX(create_date),
       SUM(assessment_mh_flag) mh_flag_sum, SUM(substance_flag) substance_flag_sum
FROM cleaned.jocojimspretrialassessdata;

-- ============================================================
-- MEDACT ambulance runs
-- ============================================================

SELECT COUNT(*) rows, COUNT(DISTINCT hash_clientssn) distinct_people,
       MIN(incidentdate), MAX(incidentdate)
FROM cleaned.jocomedactincidents;

-- Top primary impressions (look for MH/psychiatric-related crisis calls)
SELECT primaryimpression, COUNT(*) FROM cleaned.jocomedactincidents
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

-- ============================================================
-- PD arrests
-- ============================================================

SELECT COUNT(*) rows, COUNT(DISTINCT hash_ssn) distinct_people,
       MIN(date_arr), MAX(date_arr)
FROM cleaned.jocopdarrests;

-- ============================================================
-- MHC diagnoses / admissions / discharges
-- ============================================================

SELECT COUNT(*) rows, COUNT(DISTINCT patid) distinct_people, MIN(dx_date), MAX(dx_date)
FROM cleaned.jocojcmhcdiagnoses;

SELECT diagnosis_dsm5_classification, COUNT(*) FROM cleaned.jocojcmhcdiagnoses
GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

SELECT
  (SELECT COUNT(*) FROM cleaned.jocojcmhcadmissions) admissions,
  (SELECT COUNT(*) FROM cleaned.jocojcmhcdischarges) discharges;

-- ============================================================
-- NOT YET EXPLORED (confirmed to exist, flagged for a follow-up pass)
-- ============================================================
-- KDOC (state corrections/probation): raw schema only, no `cleaned` version yet
--   raw.jocokdocassessment, jocokdoccaseplangoals, jocokdocccsar, jocokdoccourtcase,
--   jocokdocdemographics, jocokdocdrugtesting, jocokdocinterventions, jocokdocstatus
-- JCDHE (county health encounters): cleaned.jocojcdheencounter
