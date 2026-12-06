"""
EDA in-class exercise: what's actually in the jail_mh2 data?

Connects to johnson_county_ddj_jail_mh2 and answers the three prompts:
  1. How much, and how many?
  2. What happens to a person over time?
  3. Which person do you have the whole picture for?

Run with: python eda.py
Requires: pip install -r requirements.txt
Credentials are picked up automatically from ~/.pgpass (no password in this file).
"""

import psycopg2

DB_HOST = "database.mlpolicylab.dssg.io"
DB_NAME = "johnson_county_ddj_jail_mh2"
DB_USER = "vidhikot"


def connect():
    return psycopg2.connect(host=DB_HOST, dbname=DB_NAME, user=DB_USER)


def run(cur, sql, params=None):
    cur.execute(sql, params)
    if cur.description is None:
        return None
    cols = [c.name for c in cur.description]
    rows = cur.fetchall()
    return cols, rows


def show(title, cols, rows):
    print(f"\n--- {title} ---")
    print(" | ".join(cols))
    for row in rows:
        print(" | ".join(str(v) for v in row))


def section1_how_much(cur):
    print("\n" + "=" * 70)
    print("PART 1: HOW MUCH, AND HOW MANY?")
    print("=" * 70)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS rows, COUNT(DISTINCT mni_no) AS distinct_people,
               MIN(booking_date) AS min_date, MAX(booking_date) AS max_date
        FROM cleaned.jocojimsinmatedata;
    """)
    show("Jail bookings: totals (note - includes exact-duplicate rows, see below)", cols, rows)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS rows, COUNT(DISTINCT booking_no) AS distinct_bookings
        FROM cleaned.jocojimsinmatedata;
    """)
    show("Jail bookings: row count vs distinct booking_no (every booking is duplicated once)", cols, rows)

    cols, rows = run(cur, """
        SELECT EXTRACT(YEAR FROM booking_date) AS yr, COUNT(*) AS bookings,
               COUNT(DISTINCT mni_no) AS people
        FROM cleaned.jocojimsinmatedata
        GROUP BY 1 ORDER BY 1;
    """)
    show("Jail bookings per year", cols, rows)

    cols, rows = run(cur, """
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
    """)
    show("Distinct bookings per person (deduplicated)", cols, rows)

    cols, rows = run(cur, """
        SELECT EXTRACT(YEAR FROM booking_date) AS yr,
               COUNT(*) AS bookings,
               COUNT(mhs_total) AS with_mhs_screen,
               ROUND(100.0 * COUNT(mhs_total) / COUNT(*), 1) AS pct_screened
        FROM cleaned.jocojimsinmatedata
        GROUP BY 1 ORDER BY 1;
    """)
    show("Mental-health screening coverage by year (mhs_total populated) - rollout started 2016", cols, rows)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS rows, COUNT(DISTINCT patid) AS distinct_people,
               MIN(svc_date) AS min_date, MAX(svc_date) AS max_date
        FROM cleaned.jocojcmhcservices;
    """)
    show("Community MH center services: totals", cols, rows)

    cols, rows = run(cur, """
        SELECT EXTRACT(YEAR FROM svc_date) AS yr, COUNT(*) AS svcs, COUNT(DISTINCT patid) AS people
        FROM cleaned.jocojcmhcservices
        GROUP BY 1 ORDER BY 1;
    """)
    show("MH center services per year (note the ~7x jump in 2000 - new system went live)", cols, rows)

    cols, rows = run(cur, """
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
    """)
    show("MH center services per person distribution", cols, rows)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS future_bookings FROM cleaned.jocojimsinmatedata WHERE booking_date > CURRENT_DATE;
    """)
    show("Sanity check: bookings dated in the future (should be 0)", cols, rows)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS negative_stays FROM cleaned.jocojimsinmatedata WHERE release_date < booking_date;
    """)
    show("Sanity check: release before booking (should be 0)", cols, rows)

    cols, rows = run(cur, """
        SELECT DISTINCT mni_no, booking_no, booking_date, release_date, (release_date - booking_date) AS days
        FROM cleaned.jocojimsinmatedata WHERE release_date IS NOT NULL
        ORDER BY (release_date - booking_date) DESC LIMIT 5;
    """)
    show("Longest jail stays (watch for suspiciously round durations)", cols, rows)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS n, COUNT(DISTINCT patid) AS distinct_people
        FROM cleaned.jocojcmhcservices WHERE svc_date = '1980-12-14';
    """)
    show("Weird data: MH service records all dated exactly 1980-12-14 (placeholder date)", cols, rows)


def section2_person_over_time(cur):
    print("\n" + "=" * 70)
    print("PART 2: WHAT HAPPENS TO A PERSON OVER TIME?")
    print("=" * 70)

    cols, rows = run(cur, """
        SELECT service_desc, COUNT(*) FROM cleaned.jocojcmhcservices
        GROUP BY service_desc ORDER BY 2 DESC LIMIT 15;
    """)
    show("MH center event types (top 15)", cols, rows)

    cols, rows = run(cur, """
        SELECT final_dispo_33, COUNT(*) FROM raw.jocojimsmnhdata GROUP BY 1 ORDER BY 2 DESC LIMIT 10;
    """)
    show("Jail crisis-team (MCRT) contact dispositions", cols, rows)

    # Person with the most bookings
    cols, rows = run(cur, """
        WITH b AS (SELECT DISTINCT mni_no, booking_no FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL)
        SELECT mni_no, COUNT(*) AS n FROM b GROUP BY mni_no ORDER BY n DESC LIMIT 1;
    """)
    show("Person with the most bookings", cols, rows)
    top_mni_no = rows[0][0]

    cols, rows = run(cur, """
        SELECT 'BOOKING' AS event_type, booking_date::text AS event_date,
               'release: ' || COALESCE(release_date::text, '?') AS detail
        FROM (SELECT DISTINCT booking_no, booking_date, release_date
              FROM cleaned.jocojimsinmatedata WHERE mni_no = %s) b
        UNION ALL
        SELECT 'MCRT_CONTACT', book_date_12,
               'dispo: ' || final_dispo_33 || ' assert:' || mcrt_assert_18
        FROM raw.jocojimsmnhdata WHERE mni_13::integer = %s
        ORDER BY 2;
    """, (top_mni_no, top_mni_no))
    show(f"Full timeline for mni_no={top_mni_no} (bookings + crisis-team contacts)", cols, rows)

    # A single-booking person, for contrast
    cols, rows = run(cur, """
        WITH ones AS (SELECT DISTINCT mni_no, booking_no FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL),
        c AS (SELECT mni_no FROM ones GROUP BY mni_no HAVING COUNT(*) = 1)
        SELECT mni_no FROM c LIMIT 1;
    """)
    single_mni_no = rows[0][0]

    cols, rows = run(cur, """
        SELECT DISTINCT booking_no, booking_date, release_date, age, sex, race, mhs_total, bjmhs_referred
        FROM cleaned.jocojimsinmatedata WHERE mni_no = %s;
    """, (single_mni_no,))
    show(f"Full record for a single-booking person (mni_no={single_mni_no})", cols, rows)


def section3_whole_picture(cur):
    print("\n" + "=" * 70)
    print("PART 3: WHICH PERSON DO YOU HAVE THE WHOLE PICTURE FOR?")
    print("=" * 70)
    print("Jail (mni_no) and the MH Center (patid) are different agencies with different IDs.")
    print("They're linked via raw.jocojococlient, a probabilistic name/DOB/SSN crosswalk to a shared joid.")
    print("Materializing into temp tables first - direct joins against the crosswalk are slow (foreign table).")

    cur.execute("""
        CREATE TEMP TABLE jail_map AS
        SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
        WHERE source = 'jocoJIMSNameIndex.MNI_NO_0';
    """)
    cur.execute("""
        CREATE TEMP TABLE mhc_map AS
        SELECT sourceid::integer AS id, joid FROM raw.jocojococlient
        WHERE source = 'jocoJCMHCDemographics.PATID';
    """)
    cur.execute("""
        CREATE TEMP TABLE jail_ids AS
        SELECT DISTINCT mni_no AS id FROM cleaned.jocojimsinmatedata WHERE mni_no IS NOT NULL;
    """)
    cur.execute("""
        CREATE TEMP TABLE mhc_ids AS
        SELECT DISTINCT patid AS id FROM cleaned.jocojcmhcdemographics WHERE patid IS NOT NULL;
    """)
    cur.execute("""
        CREATE TEMP TABLE jail_joid AS
        SELECT DISTINCT jm.joid FROM jail_map jm JOIN jail_ids ji ON jm.id = ji.id;
    """)
    cur.execute("""
        CREATE TEMP TABLE mhc_joid AS
        SELECT DISTINCT mm.joid FROM mhc_map mm JOIN mhc_ids mi ON mm.id = mi.id;
    """)

    cols, rows = run(cur, "SELECT COUNT(*) AS jail_people_matched_to_joid FROM jail_joid;")
    show("Jail people resolved to a joid", cols, rows)

    cols, rows = run(cur, "SELECT COUNT(*) AS mhc_people_matched_to_joid FROM mhc_joid;")
    show("MH center people resolved to a joid", cols, rows)

    cols, rows = run(cur, """
        SELECT COUNT(*) AS in_both
        FROM jail_joid j JOIN mhc_joid m ON j.joid = m.joid;
    """)
    show("People appearing in BOTH jail bookings and the MH center", cols, rows)

    # Tighter cut: people flagged positive on the jail's own MH screen
    cur.execute("""
        CREATE TEMP TABLE screened_pos AS
        SELECT DISTINCT mni_no FROM cleaned.jocojimsinmatedata WHERE bjmhs_referred = 1;
    """)
    cols, rows = run(cur, """
        SELECT
          COUNT(*) AS n_screened_positive,
          COUNT(*) FILTER (WHERE jm.joid IS NOT NULL AND mj.joid IS NOT NULL) AS also_known_to_mhc
        FROM screened_pos sp
        LEFT JOIN jail_map jm ON jm.id = sp.mni_no
        LEFT JOIN mhc_joid mj ON mj.joid = jm.joid;
    """)
    show("Of people flagged positive on the jail's own MH screen (2016+), how many are known to the MH center?", cols, rows)


def main():
    conn = connect()
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            section1_how_much(cur)
            section2_person_over_time(cur)
            section3_whole_picture(cur)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
