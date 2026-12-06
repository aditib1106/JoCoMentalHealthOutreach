# What We Built, in Plain Language

*Johnson County Mental Health — Jail Rebooking Project*
*Last updated: 2026-09-14*

This note explains, without jargon, what our SQL actually does, why we made the
choices we made, and what we are ultimately trying to predict. Anyone on the team
(or a peer reviewer) should be able to read this and understand the data build.

---

## 1. The problem in one sentence

Each month, Johnson County Mental Health Center (JCMHC) can proactively reach out
to about **100 people**. We want to help them spend that limited capacity on the
people most likely to end up back in jail — so outreach goes where it can do the
most good.

So the machine-learning question is: **for a person leaving jail today, how likely
are they to be booked back into jail within the next 12 months?** Rank people by
that risk, and the top of the list is who JCMHC should call first.

---

## 2. The core problem with the data: everyone has many IDs

The county's data comes from **seven separate systems** — the jail, the mental
health center, police arrests, the health department, EMS/ambulance, a secondary
booking system, and state corrections. Each system was built independently, so the
**same real person has a different ID number in each one.** The jail knows you as
an `mni_no`; the mental health center knows you as a `patid`; the police know you
as a `name_id`; and so on. None of these systems talks to the others.

This is normal. Think of your own life: your university ID, your driver's license,
your bank account number, and your passport are all different numbers for the same
you. Nobody can change all those systems to agree on one number — so instead you
keep a **lookup table** that says "these four numbers all belong to one person."

The county did exactly that. There is one master table, `raw.jocojococlient`,
that acts as the **Rosetta Stone**: it assigns every real person a single stable
ID called a **`joid`**, and then lists all the system-specific IDs that belong to
that `joid`. This table is the foundation of everything we do. Our professor
confirmed in class that this is the intended starting point.

---

## 3. The trap we avoided: one person, several IDs *within the same system*

Here's the subtle part. We assumed each person had exactly one ID per system. That
turned out to be **wrong.** When we checked, we found that a single person (`joid`)
often maps to **two or three** mental-health `patid`s — because over the years the
system created duplicate records for the same person that were later recognized as
the same individual.

Our first version of the lookup collapsed each person to a single ID using a
"just keep one" rule (`MAX`). That would have **silently thrown away** the other
IDs — meaning all the diagnoses, services, and appointments filed under the
discarded IDs would simply vanish, and we'd never see an error. This is the single
most dangerous kind of bug in this project: the query runs fine and gives you a
confident, wrong answer.

**The fix:** we switched to a **"long" lookup table** (`person_crosswalk_long`)
that keeps *every* (person, system, ID) combination as its own row. When we later
pull someone's mental-health history, we gather records across *all* of their IDs,
not just one. No data silently disappears.

---

## 4. What kind of "merge" is this?

We are **not** building one giant table that mashes all seven systems together
side-by-side. That would be enormous, mostly empty, and impossible to reason about.

Instead we build **layered views** (a view is a saved query that behaves like a
table but stores no data itself — it re-runs on demand, so it's always current and
costs no storage). Each layer adds one idea on top of the last:

| Layer | View name | What it adds |
|------:|-----------|--------------|
| Lookup | `person_crosswalk_long` | The Rosetta Stone: every person↔system↔ID link. |
| Cohort | `release_events` | One row per **adult release from jail**, tagged with the person's `joid`. This is our unit of analysis. |
| Label | `release_events_labeled` | Adds a yes/no: **were they booked again within 12 months?** (what we're predicting) |
| Eligibility | `release_events_final` | Adds a yes/no: **does this person have any mental-health history?** (who the outreach is for) |

The "merge" itself is an **inner join** from the jail's inmate table to the lookup
table on the jail ID, so every release event carries a `joid`. From there, other
systems (mental health, police, EMS) are joined *through the `joid`* — one join per
system, each on its own — never all at once. This keeps every join simple, correct,
and easy to check.

**`release_events_final` is the "final merge"** for the proposal. Everything else
— date filtering, feature building, train/test splits — hangs off it without
rebuilding it.

---

## 5. Are we using all the tables? No — and here's why

We are deliberately using a **small, purposeful set** of tables right now, not all
100. The reason: for the proposal we need the *skeleton* — who's in the cohort,
what we predict, and who's eligible — not every possible predictor. More tables get
added later as **features**, once the skeleton is proven correct.

**In use now:**
- `raw.jocojococlient` — the lookup table (mandatory foundation).
- `cleaned.jocojimsinmatedata` — jail bookings and releases. This is both our
  **cohort** (each release = one prediction opportunity) and our **label** source
  (a later booking = rebooking).

**Identified for later, as features** (not merged yet):
- Mental health: `jocojcmhcdiagnoses`, `jocojcmhcservices`,
  `jocojcmhcdnkas` (missed appointments — a strong dropout signal),
  `jocojcmhccalldetails` (crisis/suicide-risk flags).
- Jail risk assessments: `jocojimslsirdata` (criminogenic risk scores),
  `jocojimspretrialassessdata` (mental-health & substance flags).
- Prior justice contact: `jocopdarrests`, and jail booking history itself.

**Intentionally excluded / handled with care:**
- The ~19 million "source-less" rows in the lookup table (internal linkage rows
  with no system attached) — we filter these out.
- Juvenile tables and non-jail JIMS contacts (citations, summonses, warrants) —
  excluded from the cohort because our intervention is about **adults leaving
  jail**, not everyone the justice system ever touched.
- EMS (`medact`) is *linkable* (we confirmed this) but noisier; it's a candidate
  feature, not part of the skeleton.

The guiding principle: **start with the smallest correct thing, prove it, then
grow.** That matches the course's iteration philosophy (a working end-to-end
pipeline first, improvements later).

---

## 6. What the numbers tell us so far (all verified by query)

- **51,422** people appear in *both* the jail and the mental health systems. That
  is the maximum population this program could ever target. Put differently,
  **46%** of everyone JCMHC has ever seen has also been in county jail — the
  statistic that motivates the whole project.
- **173,083** adults generate **428,425** release events (about **2.5 releases
  per person** on average — the recidivism pattern in miniature). *Corrected
  2026-09-16: this was originally computed as 856,850 (~5/person), which was
  2x too high — `release_events` was accidentally built off the raw jail
  table before the row-deduplication fix described in Trap 2/3 below was
  actually applied to the SQL. See `sql/mapping/README.md` "Fix applied" for
  the full explanation.* Because people repeat, we must split train/test data
  **by person**, so nobody appears on both sides.
- **38.4%** of releases are followed by another booking within 12 months. This is a
  balanced, learnable problem — and it sets the bar: picking 100 people at random
  would catch ~38 rebookings, so our model has to make its top-100 much denser
  than that.
- The data spans **1988 to June 2019**. Because we need to see 12 months *after*
  each release to know the outcome, our usable labels stop around **mid-2018**.

---

## 7. Guardrails we're keeping

- **Nothing leaves the secure server.** Only schema, counts, and aggregates are
  ever shared or committed. Never individual rows.
- **No leakage:** every predictor we build will use only information dated
  *strictly before* the release date. A single stray "last updated" field can leak
  the answer, so we check dates deliberately.
- **Fairness is in scope:** age, race, and sex are available and we will report how
  the model's accuracy differs across groups, since targeting decisions affect real
  people.
- **Reproducibility:** every view lives in a `.sql` file in the repo, layered so
  anyone can rebuild the whole thing from scratch in order.
