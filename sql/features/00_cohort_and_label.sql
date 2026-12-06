-- 00_cohort_and_label.sql
-- Purpose: Build the analytical spine of the project as three stacked views:
--            release_events          -> the cohort (one row per adult release)
--            release_events_labeled  -> + the 12-month rebooking label
--            release_events_final    -> + a mental-health-history eligibility flag
--          release_events_final IS the "final merge" for the proposal. Cohort
--          date-windowing, feature joins, and temporal splits all hang off it
--          WITHOUT rebuilding it.
-- Author:  Afaq
-- Depends: person_crosswalk_long (sql/mapping/01_person_crosswalk.sql),
--          cleaned.jocojimsinmatedata
--
-- DESIGN NOTES
--   Unit of analysis : a RELEASE EVENT, not a person. ~173k people generate
--                      ~857k releases (avg ~5 each) -- the recidivism signal.
--                      => when splitting train/test, split by PERSON (joid) so
--                         the same person can't leak across folds.
--   Label            : rebooked into JIMS within 12 months of release.
--   Prediction date  : release_date (the natural outreach touchpoint).
--   Date window      : base views stay FULL-HISTORY (1988-2019). Apply modeling
--                      windows at query time, e.g. releases 2013..mid-2018 so the
--                      12-month label is fully observable (data ends Jun 2019).

-- ---------------------------------------------------------------------------
-- DEDUP: cleaned.jocojimsinmatedata rows are each exactly duplicated once
--   (859,702 raw rows vs 429,851 distinct booking_no, verified 2026-09-16 --
--   the same finding documented in README.md "Trap 2/3" and
--   DATA_BUILD_EXPLAINER.md, but that fix was never actually applied below --
--   release_events was built straight off the raw table and its row count
--   was ~2x too high as a result. Applying the fix here, exactly as the docs
--   already specify: DISTINCT ON (mni_no, booking_date, booking_time,
--   release_date, release_time) -- the times distinguish genuine same-day
--   re-bookings from the row-doubling (Trap 3).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW jocojimsinmatedata_dedup AS
SELECT DISTINCT ON (mni_no, booking_date, booking_time, release_date, release_time)
    *
FROM cleaned.jocojimsinmatedata;

-- ---------------------------------------------------------------------------
-- COHORT: every adult release from county jail, mapped to joid.
--   VERIFIED FUNNEL (2026-09-14): 594,657 in JIMS crosswalk -> 173,376 have an
--   actual inmate row -> 173,176 have release_date -> 173,175 have DOB ->
--   173,083 adults. The big drop is at "has an inmate row" (most JIMS crosswalk
--   entries are citations/summons/warrants, never a jail stay), NOT a bad join.
--   CORRECTED RESULT (2026-09-16, after the dedup fix above): 428,425 release
--   events across 173,083 people (~2.5 each, not ~5 -- the person count was
--   never wrong, only the event count, since COUNT(DISTINCT joid) is
--   dedup-immune but COUNT(*) was counting every event twice).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW release_events AS
SELECT
    j.mni_no,
    x.joid,
    j.booking_date,
    j.release_date,
    DATE_PART('year', AGE(j.release_date, j.date_of_birth)) AS age_at_release
FROM jocojimsinmatedata_dedup j
JOIN person_crosswalk_long x
    ON x.system = 'jims'
   AND x.sourceid::int = j.mni_no     -- cast DOWN to int; avoids the padding trap
WHERE j.release_date   IS NOT NULL
  AND j.date_of_birth  IS NOT NULL
  AND DATE_PART('year', AGE(j.release_date, j.date_of_birth)) >= 18;   -- adults

-- Sanity check (run manually):
-- SELECT COUNT(*) AS release_events, COUNT(DISTINCT joid) AS people FROM release_events;
--   -> expect ~428,425 events / ~173,083 people

-- ---------------------------------------------------------------------------
-- LABEL: was the person booked again within 12 months of this release?
--   EXISTS on the same mni_no with a later booking inside the window. This
--   query was already dedup-safe (EXISTS only needs one match), so the
--   dedup fix above doesn't change this logic -- only the row count of
--   release_events itself was affected.
--   CORRECTED base rate (releases on/before 2018-06-01, where 12mo is
--   observable): 38.4% over 411,139 observable events (not 822,278 -- same
--   2x row-count issue; the RATE was already correct since it's a ratio and
--   duplication cancels out, only the raw event count was wrong).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW release_events_labeled AS
SELECT
    r.*,
    EXISTS (
        SELECT 1
        FROM cleaned.jocojimsinmatedata j2
        WHERE j2.mni_no       = r.mni_no
          AND j2.booking_date >  r.release_date
          AND j2.booking_date <= r.release_date + INTERVAL '12 months'
    ) AS rebooked_12mo
FROM release_events r;

-- ---------------------------------------------------------------------------
-- ELIGIBILITY: does this person have ANY prior contact with JCMHC?
--   This flag turns the cohort into the primary "mental-health outreach"
--   population (Option A). Filter has_mh_history = TRUE to model that group;
--   keep it as a feature to model all releases (Option B extension).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW release_events_final AS
SELECT
    rl.*,
    EXISTS (
        SELECT 1 FROM person_crosswalk_long x
        WHERE x.joid = rl.joid AND x.system = 'jcmhc'
    ) AS has_mh_history
FROM release_events_labeled rl;
