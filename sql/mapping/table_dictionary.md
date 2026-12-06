# Table dictionary — johnson_county_ddj_jail_mh2

What each table actually represents, in plain language. Use `cleaned.*` versions unless a
table only exists in `raw`. Every table below is de-identified administrative data from a
Johnson County, KS agency.

Person-linking: agencies use their own local IDs (`mni_no` for jail, `patid` for MHC, etc.).
`raw.jocojococlient` is a probabilistic crosswalk mapping each agency's local ID to a shared
`joid` — that's how you connect "this jail person" to "this MHC person." It is NOT exact
(name/DOB/SSN matching), so treat cross-system links as noisy, not ground truth.

---

## Jail (JIMS / AIMS) — Justice Information Management System

| Table | Grain (1 row =) | Key columns | Notes |
|---|---|---|---|
| `cleaned.jocojimsinmatedata` | one jail booking | `mni_no` (person), `booking_no` (booking), `booking_date`, `release_date`, `age`,`sex`,`race`, `mhs1`-`mhs8`/`mhs_total`/`bjmhs_referred` (MH screen) | **Core table.** 429,851 distinct bookings, 179,494 people, 1987–2019. Raw table has each row exactly duplicated — always dedupe on `booking_no`. MH screen only populated from 2016 on. |
| `cleaned.jocojimscasedata` | one court case tied to a booking | case no, links to `jocojimsinmatecharges` | Case-level info, not booking-level. |
| `cleaned.jocojimsinmatecharges` | one charge within a booking | `booking_no`, charge code/description | What someone was actually charged with — useful for filtering to relevant offense types or as a feature. |
| `cleaned.jocojimsbailhstdata` / `jocojimsbailhstbailinfo` | bail history record | `booking_no`/case, bail amount/status | Bail set/posted history. |
| `cleaned.jocojimslsirdata` | one LSI-R risk/needs assessment | `lsir_no`, `assessment_date`, `ans_1`-`ans_54`, `total_score`/`score` | 54-item risk-needs inventory. 27,166 assessments, 2005–2019. JoCo's MH-need definition: `ans_37`-`ans_50` any = 1, or `ans_39`/`ans_40` = 0 → flags 78% of assessments. |
| `cleaned.jocojimspretrialassessdata` | one pretrial risk assessment | `assessment_mh_flag`, `substance_flag`, `risk_level`, `total_score` | 24,335 assessments, 2012–2019. Explicit MH/substance flags — a second, independent "does this person have MH needs" signal. |
| `raw.jocojimsmnhdata` | one Mobile Crisis Response Team (MCRT) contact | `mni_13` (≈ mni_no), `book_date_12`, `final_dispo_33` (disposition), `mcrt_assert_18` | Crisis-team encounters tied to jail bookings — dispositions like declined, referred inpatient, no response. Only in `raw`. |
| `raw.jocojimsprobationdata` / `jocojimsprobstatus` / `jocojimsprobdrugtest` | probation record / status / drug test | tied to case/person | County-level probation (distinct from state KDOC probation below). |
| `raw.jocojimswarrant*` | warrant history | person/case | Active/historical warrants. |
| `raw.jocojimsnameindex` | person name index | `mni_no` | The master name index the jail system's IDs are drawn from. |

## Community Mental Health Center (JCMHC)

| Table | Grain (1 row =) | Key columns | Notes |
|---|---|---|---|
| `cleaned.jocojcmhcservices` | one service contact | `patid`, `svc_date`, `service_desc` | **Core table.** 4.6M records, 78,723 people. `service_desc` includes therapy, case management, crisis phone calls, psych rehab, etc. Usable volume starts ~2000. |
| `cleaned.jocojcmhcdemographics` | one person (demographics) | `patid` | Basic demo info per MHC patient. A `_dedupe` version also exists. |
| `cleaned.jocojcmhcdiagnoses` | one diagnosis record | `patid`, `dx_date`, `dx_code`, `diagnosis_dsm5_classification` | 527,378 records, 81,049 people. DSM-5 category breakdown available (depressive, anxiety, bipolar, psychotic, substance-related, trauma, etc.) — much more specific than "had contact." |
| `cleaned.jocojcmhcadmissions` | one program admission | `patid`, `admit_date`, `program_description` | 174,101 admissions. |
| `cleaned.jocojcmhcdischarges` | one program discharge | `patid`, `admit_date`, `dschg_date`, `discharge_reason`, `discharge_category` | 93,365 discharges. Discharge reason lets you distinguish "completed program" from "dropped out." |
| `cleaned.jocojcmhcoutcomes` | one outcome measurement | `patid` | Clinical outcome tracking (not yet explored in depth). |
| `cleaned.jocojcmhccalldetails` | one crisis/call-line contact | `patid` | Call-line detail, related to `service_desc` crisis-call entries. |
| `cleaned.jocojcmhcincomestatus` / `jocojcmhcinsurancestatus` / `jocojcmhcvocationalstatus` | status snapshot | `patid` | Socioeconomic context fields — income, insurance, employment status. |
| `cleaned.jocojcmhcdnkas` | did-not-keep-appointment record | `patid` | Missed-appointment tracking — potential engagement/no-show feature. |

## Police Department (PD)

| Table | Grain (1 row =) | Key columns | Notes |
|---|---|---|---|
| `cleaned.jocopdarrests` | one arrest | `hash_ssn`, `date_arr`, `charge`, `agency` | 110,168 arrests but only 9,945 distinct people — thin person-coverage vs. jail bookings, so likely supplementary rather than primary. Distinct from *jail bookings*: an arrest doesn't always lead to a county jail booking. |
| `cleaned.jocopdarrestscharges` | one charge within an arrest | `armainid`, `chrgdesc`, `chargetype` | Charge-level detail for `jocopdarrests`. |
| `raw.jocopdcallsforservice` | one police call for service | — | Not yet explored — broader than arrests (includes calls that didn't lead to arrest). |

## MEDACT (ambulance / first responders)

| Table | Grain (1 row =) | Key columns | Notes |
|---|---|---|---|
| `cleaned.jocomedactincidents` | one ambulance run | `hash_clientssn`, `incidentdate`, `primaryimpression`, `secondaryimpression`, `chiefcomplaint`, `disposition` | 616,886 incidents, 95,837 people, 2010–2019. "BEHAVIORAL/PSYCHIATRIC DISORDER" is already a top-10 `primaryimpression` — direct crisis-event signal. |

## County Health (JCDHE)

| Table | Grain (1 row =) | Key columns | Notes |
|---|---|---|---|
| `cleaned.jocojcdheencounter` | one health-department encounter | `patient_no`, `encounter_date`, `program`, `cosite` | General county health encounters, not MH-specific. `cosite` 14005 = Olathe, 14012 = Mission. **Not yet explored numerically.** |

## Kansas Dept. of Corrections (KDOC) — state level, `raw` schema only

| Table | Grain (1 row =) | Notes |
|---|---|---|
| `raw.jocokdocdemographics` | one person (state-level) | — |
| `raw.jocokdocassessment` | one state risk/needs assessment | — |
| `raw.jocokdoccaseplangoals` | one case-plan goal | — |
| `raw.jocokdocccsar` | one CCSAR (substance abuse risk) record | — |
| `raw.jocokdoccourtcase` | one state court case | — |
| `raw.jocokdocdrugtesting` | one drug test | — |
| `raw.jocokdocinterventions` | one intervention/program record | — |
| `raw.jocokdocstatus` | one status snapshot (e.g. incarcerated/on probation) | — |
| **All of KDOC**: not yet explored numerically. This is *state*-level (vs. county jail) — useful for catching people whose "rebooking" risk shows up as state incarceration/probation instead of a return to the county jail, which the county-jail-only outcome would otherwise miss. |

## The crosswalk

| Table | Grain (1 row =) | Key columns | Notes |
|---|---|---|---|
| `raw.jocojococlient` | one (local ID → joid) mapping | `source` (which system/column, e.g. `'jocoJIMSNameIndex.MNI_NO_0'`, `'jocoJCMHCDemographics.PATID'`), `sourceid`/`hash_sourceid`, `joid` | **The join key across every system above.** Filter `source` to the system you're linking from, then join on `sourceid = <local id>` to get `joid`, then join `joid` to other systems' entries in this same table. Probabilistic match — not exact. Foreign table (no query-planner stats), so `SET enable_nestloop = off;` before joining against it, or `MATERIALIZED` your CTEs (see `eda.sql` for the pattern). |

---

## Quick reference: which table answers which question

- "Was this person ever in county jail, and when?" → `cleaned.jocojimsinmatedata`
- "Does this person have an MH need, by which measure?" → BJMHS (`jocojimsinmatedata.mhs_total`/`bjmhs_referred`, 2016+), LSI-R (`jocojimslsirdata`, 2005+, broadest), or pretrial (`jocojimspretrialassessdata.assessment_mh_flag`, 2012+)
- "Is this person already getting MH care?" → `cleaned.jocojcmhcservices` (any contact), `jocojcmhcdiagnoses` (what kind), `jocojcmhcadmissions`/`discharges` (engagement/completion)
- "Did this person have a recent psychiatric crisis event outside jail?" → `cleaned.jocomedactincidents` (ambulance) or `raw.jocojimsmnhdata` (MCRT crisis-team contact)
- "Did this person get arrested/reoffend outside the county jail system?" → `cleaned.jocopdarrests` (local PD) or `raw.jocokdoc*` (state-level)
- "How do I connect a jail person to their MHC record?" → `raw.jocojococlient`, `source='jocoJIMSNameIndex.MNI_NO_0'` and `source='jocoJCMHCDemographics.PATID'`, joined on shared `joid`
