-- EDA in-class exercise: what's actually in the jail_mh2 data?
-- Database: johnson_county_ddj_jail_mh2
--
-- Run with:
--   psql -h database.mlpolicylab.dssg.io -U abagwe -d johnson_county_ddj_jail_mh2 -f eda.sql
-- or paste sections into DBeaver / DBVisualizer.
-- Credentials come from ~/.pgpass automatically when run via psql from this account.
--
-- In DBeaver/DBVisualizer: run this as ONE script execution (DBeaver: Alt+X /
-- "Execute SQL Script"), not statement-by-statement. Every query below is self-contained
-- (no CREATE TEMP TABLE), so it also works fine if you do run pieces individually.

\timing on

-- The foreign tables here (raw.jocojococlient etc.) have no statistics, so the planner
-- badly underestimates join sizes and can pick a nested-loop plan that runs for hours.
-- This forces hash joins instead. Safe to leave on for the whole session.
SET enable_nestloop = off;

-- ============================================================
-- PART 1: HOW MUCH, AND HOW MANY?
-- ============================================================

-- Jail bookings: totals (note - includes exact-duplicate rows, see below)
SELECT COUNT(*) AS rows, COUNT(DISTINCT mni_no) AS distinct_people,
       MIN(booking_date) AS min_date, MAX(booking_date) AS max_date
FROM cleaned.jocojimsinmatedata;

-- Jail bookings: row count vs distinct booking_no (every booking is duplicated once)
SELECT COUNT(*) AS rows, COUNT(DISTINCT booking_no) AS distinct_bookings
FROM cleaned.jocojimsinmatedata;

-- Jail bookings per year
SELECT EXTRACT(YEAR FROM booking_date) AS yr, COUNT(*) AS bookings,
       COUNT(DISTINCT mni_no) AS people
FROM cleaned.jocojimsinmatedata
GROUP BY 1 ORDER BY 1;

-- Distinct bookings per person (deduplicated)
WITH b AS (SELECT DISTINCT mni_no, booking_no FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL),
cnt AS (SELECT mni_no, COUNT(*) AS n FROM b GROUP BY mni_no)
SELECT
  COUNT(*) FILTER (WHERE n=1) AS exactly_1,
  COUNT(*) FILTER (WHERE n BETWEEN 2 AND 5) AS n_2_5,
  COUNT(*) FILTER (WHERE n BETWEEN 6 AND 10) AS n_6_10,
  COUNT(*) FILTER (WHERE n BETWEEN 11 AND 50) AS n_11_50,
  COUNT(*) FILTER (WHERE n > 50) AS n_over_50,
  MAX(n) AS max_bookings,
  COUNT(*) AS total_people
FROM cnt;

-- Mental-health screening coverage by year (mhs_total populated) - rollout started 2016
SELECT EXTRACT(YEAR FROM booking_date) AS yr,
       COUNT(*) AS bookings,
       COUNT(mhs_total) AS with_mhs_screen,
       ROUND(100.0 * COUNT(mhs_total) / COUNT(*), 1) AS pct_screened
FROM cleaned.jocojimsinmatedata
GROUP BY 1 ORDER BY 1;

-- Community MH center services: totals
SELECT COUNT(*) AS rows, COUNT(DISTINCT patid) AS distinct_people,
       MIN(svc_date) AS min_date, MAX(svc_date) AS max_date
FROM cleaned.jocojcmhcservices;

-- MH center services per year (note the ~7x jump in 2000 - new system went live)
SELECT EXTRACT(YEAR FROM svc_date) AS yr, COUNT(*) AS svcs, COUNT(DISTINCT patid) AS people
FROM cleaned.jocojcmhcservices
GROUP BY 1 ORDER BY 1;

-- MH center services per person distribution
WITH cnt AS (SELECT patid, COUNT(*) AS n FROM cleaned.jocojcmhcservices WHERE patid IS NOT NULL GROUP BY patid)
SELECT
  COUNT(*) FILTER (WHERE n=1) AS exactly_1,
  COUNT(*) FILTER (WHERE n BETWEEN 2 AND 5) AS n_2_5,
  COUNT(*) FILTER (WHERE n BETWEEN 6 AND 10) AS n_6_10,
  COUNT(*) FILTER (WHERE n BETWEEN 11 AND 50) AS n_11_50,
  COUNT(*) FILTER (WHERE n BETWEEN 51 AND 100) AS n_51_100,
  COUNT(*) FILTER (WHERE n > 100) AS n_over_100,
  MAX(n) AS max_svcs
FROM cnt;

-- Sanity check: bookings dated in the future (should be 0)
SELECT COUNT(*) AS future_bookings FROM cleaned.jocojimsinmatedata WHERE booking_date > CURRENT_DATE;

-- Sanity check: release before booking (should be 0)
SELECT COUNT(*) AS negative_stays FROM cleaned.jocojimsinmatedata WHERE release_date < booking_date;

-- Longest jail stays (watch for suspiciously round durations)
SELECT DISTINCT mni_no, booking_no, booking_date, release_date, (release_date - booking_date) AS days
FROM cleaned.jocojimsinmatedata WHERE release_date IS NOT NULL
ORDER BY (release_date - booking_date) DESC LIMIT 5;

-- Weird data: MH service records all dated exactly 1980-12-14 (placeholder date)
SELECT COUNT(*) AS n, COUNT(DISTINCT patid) AS distinct_people
FROM cleaned.jocojcmhcservices WHERE svc_date = '1980-12-14';


-- ============================================================
-- PART 2: WHAT HAPPENS TO A PERSON OVER TIME?
-- ============================================================

-- MH center event types (top 15)
SELECT service_desc, COUNT(*) FROM cleaned.jocojcmhcservices
GROUP BY service_desc ORDER BY 2 DESC LIMIT 15;

-- Jail crisis-team (MCRT) contact dispositions
SELECT final_dispo_33, COUNT(*) FROM raw.jocojimsmnhdata GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

-- Person with the most bookings
WITH b AS (SELECT DISTINCT mni_no, booking_no FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL)
SELECT mni_no, COUNT(*) AS n FROM b GROUP BY mni_no ORDER BY n DESC LIMIT 1;

-- Full timeline for the person with the most bookings (bookings + crisis-team contacts)
-- self-contained: looks the top person up again instead of hardcoding their id
WITH b AS (SELECT DISTINCT mni_no, booking_no FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL),
top_person AS (SELECT mni_no FROM b GROUP BY mni_no ORDER BY COUNT(*) DESC LIMIT 1)
SELECT 'BOOKING' AS event_type, booking_date::text AS event_date,
       'release: ' || COALESCE(release_date::text, '?') AS detail
FROM (SELECT DISTINCT booking_no, booking_date, release_date
      FROM cleaned.jocojimsinmatedata WHERE mni_no = (SELECT mni_no FROM top_person)) bk
UNION ALL
SELECT 'MCRT_CONTACT', book_date_12,
       'dispo: ' || final_dispo_33 || ' assert:' || mcrt_assert_18
FROM raw.jocojimsmnhdata WHERE mni_13::integer = (SELECT mni_no FROM top_person)
ORDER BY 2;

-- Full record for a single-booking person, for contrast
WITH ones AS (SELECT DISTINCT mni_no, booking_no FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL),
single_person AS (SELECT mni_no FROM ones GROUP BY mni_no HAVING COUNT(*) = 1 LIMIT 1)
SELECT DISTINCT booking_no, booking_date, release_date, age, sex, race, mhs_total, bjmhs_referred
FROM cleaned.jocojimsinmatedata WHERE mni_no = (SELECT mni_no FROM single_person);


-- ============================================================
-- PART 3: WHICH PERSON DO YOU HAVE THE WHOLE PICTURE FOR?
-- ============================================================
-- Jail (mni_no) and the MH Center (patid) are different agencies with different IDs.
-- They're linked via raw.jocojococlient, a probabilistic name/DOB/SSN crosswalk to a shared joid.
-- MATERIALIZED forces each CTE to be computed once and reused, instead of being inlined into
-- a slow combined plan (needed because the foreign tables have no usable statistics).

-- Jail people resolved to a joid
SET enable_nestloop = off;
WITH jail_map AS MATERIALIZED (
  SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
  WHERE source = 'jocoJIMSNameIndex.MNI_NO_0'
),
jail_ids AS MATERIALIZED (
  SELECT DISTINCT mni_no AS id FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL
),
jail_joid AS MATERIALIZED (
  SELECT DISTINCT jm.joid FROM jail_map jm JOIN jail_ids ji ON jm.id = ji.id
)
SELECT COUNT(*) AS jail_people_matched_to_joid FROM jail_joid;

-- MH center people resolved to a joid
SET enable_nestloop = off;
WITH mhc_map AS MATERIALIZED (
  SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
  WHERE source = 'jocoJCMHCDemographics.PATID'
),
mhc_ids AS MATERIALIZED (
  SELECT DISTINCT patid AS id FROM cleaned.jocojcmhcdemographics WHERE patid IS NOT NULL
),
mhc_joid AS MATERIALIZED (
  SELECT DISTINCT mm.joid FROM mhc_map mm JOIN mhc_ids mi ON mm.id = mi.id
)
SELECT COUNT(*) AS mhc_people_matched_to_joid FROM mhc_joid;

-- People appearing in BOTH jail bookings and the MH center
SET enable_nestloop = off;
WITH jail_map AS MATERIALIZED (
  SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
  WHERE source = 'jocoJIMSNameIndex.MNI_NO_0'
),
jail_ids AS MATERIALIZED (
  SELECT DISTINCT mni_no AS id FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL
),
jail_joid AS MATERIALIZED (
  SELECT DISTINCT jm.joid FROM jail_map jm JOIN jail_ids ji ON jm.id = ji.id
),
mhc_map AS MATERIALIZED (
  SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
  WHERE source = 'jocoJCMHCDemographics.PATID'
),
mhc_ids AS MATERIALIZED (
  SELECT DISTINCT patid AS id FROM cleaned.jocojcmhcdemographics WHERE patid IS NOT NULL
),
mhc_joid AS MATERIALIZED (
  SELECT DISTINCT mm.joid FROM mhc_map mm JOIN mhc_ids mi ON mm.id = mi.id
)
SELECT COUNT(*) AS in_both
FROM jail_joid j JOIN mhc_joid m ON j.joid = m.joid;

-- Of people flagged positive on the jail's own MH screen (2016+), how many are known to the MH center?
SET enable_nestloop = off;
WITH jail_map AS MATERIALIZED (
  SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
  WHERE source = 'jocoJIMSNameIndex.MNI_NO_0'
),
mhc_map AS MATERIALIZED (
  SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
  WHERE source = 'jocoJCMHCDemographics.PATID'
),
mhc_ids AS MATERIALIZED (
  SELECT DISTINCT patid AS id FROM cleaned.jocojcmhcdemographics WHERE patid IS NOT NULL
),
mhc_joid AS MATERIALIZED (
  SELECT DISTINCT mm.joid FROM mhc_map mm JOIN mhc_ids mi ON mm.id = mi.id
),
screened_pos AS MATERIALIZED (
  SELECT DISTINCT mni_no FROM cleaned.jocojimsinmatedata WHERE bjmhs_referred = 1
)
SELECT
  COUNT(*) AS n_screened_positive,
  COUNT(*) FILTER (WHERE jm.joid IS NOT NULL AND mj.joid IS NOT NULL) AS also_known_to_mhc
FROM screened_pos sp
LEFT JOIN jail_map jm ON jm.id = sp.mni_no
LEFT JOIN mhc_joid mj ON mj.joid = jm.joid;
