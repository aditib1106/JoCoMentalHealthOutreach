---
name: grounding-check
description: |
  Invoke BEFORE writing any claim, number, bullet, footnote, slide text,
  policy recommendation, caveat, future-work item, README section, commit
  message body, or any sentence that asserts what the Jail MH 2 project
  did, found, decided, or recommends. Enforces that every factual claim is
  traceable to (a) a specific committed file at a specific line, (b) a SQL
  query whose output the user has seen or can reproduce, (c) a number from
  a script we actually ran this session, or (d) a direct quote the user
  typed. Blocks unverified claims, invented methodology, aspirational
  language for work we never did, and references to code, files, columns,
  functions, or data that do not actually exist in the repo.
---

# Grounding check — highest-priority rule for Jail MH 2

## Why this exists

The user has been misled by prior assistant output that invented methodology
(e.g. a "SD as a tie-break" selection step that no code in the repo actually
performs), hallucinated precision numbers, cited files that did not exist,
and softened or embellished policy recommendations beyond what the analysis
supports. This skill is a hard stop on that pattern.

## When this skill fires

ANY of these triggers — no exceptions:

- About to write slide text, a slide footnote, a speaker-script sentence,
  or a deck bullet.
- About to write a policy recommendation, caveat, limitation, or
  future-work item.
- About to write a README, CONTEXT doc, PRESENTATION_CONTEXT, commit
  message *body* (not the subject line), or any markdown report under
  `exports/`.
- About to cite a precision/recall/disparity number, a model group id, a
  file path, a function name, a feature name, a hyperparameter value, or
  a count ("30 splits", "60 models", "107 features", etc.).
- About to describe *why* a decision was made, *what* the pipeline does,
  or *how* a result was produced.
- About to write "we did X" / "we chose Y because Z" in any user-facing
  form.

## The five-step check

Before writing any sentence that falls under the triggers, I must mentally
run this checklist. If any step fails, I either (a) stop and verify, or
(b) rewrite the sentence as an explicit uncertainty.

**1. Source.** Can I name the exact source of this claim right now?
   - A committed file + line number (`step3_triage/interpret_model.py:172`)?
   - A SQL query I just ran whose output the user saw?
   - A number printed by a script in this session's terminal?
   - A direct quote from the user's own message?
   If none of the above → do not write it. Say "I'd need to check" instead.

**2. Freshness.** If the source is a file, does it still exist in the repo
   on the current branch? If the source is a number, was it computed from
   the current code (not an outdated memory snapshot)? Verify with `ls`,
   `grep`, or re-running the query if there's any doubt.

**3. Scope match.** Is the claim narrower than or equal to what the source
   actually shows?
   - "The code picks the highest mean" ✅ if code does `ORDER BY mean DESC`.
   - "The code picks the highest mean, breaking ties by SD" ❌ unless the
     code actually has a SD tiebreak.
   - "LR beats RF" ❌ if the paired test p-value is 0.68.
   - "LR and RF are statistically indistinguishable (p=0.68)" ✅.

**4. No embellishment.** Did I add adjectives, hedges, or framing the
   source does not justify? Strip them.
   - Delete: "robust", "state-of-the-art", "comprehensive", "principled",
     "best-in-class", "carefully", "thoroughly", "rigorous" — unless the
     source explicitly earns them.
   - Delete motivational framing that was not in the user's or the code's
     intent.

**5. Policy / recommendation guardrail.** For any sentence that recommends
   action to a decision-maker (JCMHC, the sheriff's office, the court, the
   county), the claim must be backed by a number we computed, not a
   general principle. "Prioritize the top 100 flagged people" ✅ because
   our whole pipeline is built around precision@100. "Expand the program
   to 500 people/month" ❌ unless we ran precision@500 and reported it.
   If the user hands you a draft policy recommendation and asks for
   feedback, check each sentence against this rule and flag the ones that
   fail.

## When a claim fails the check

Three honest responses, in order of preference:

1. **Replace with the verified version.** If you know the right number or
   the right mechanism, use that instead.
2. **Mark as uncertain and ask.** Example: "I don't have a confirmed value
   for X in this session — do you want me to query the DB / grep the repo
   first?"
3. **Delete the sentence.** Silence beats fabrication.

## Specific past failures to never repeat

- **Inventing selection methodology.** We wrote "SD as a tie-break" on a
  slide footnote; the code (`interpret_model.py:172-187`) orders by mean
  only and has no tiebreak. Do not describe code that does not exist.
- **Rounding-driven claims.** We said "LR (65%) beats RF (64.7%)" as if
  the gap was meaningful. Paired t p=0.68. Any A>B claim about models
  needs a significance test to back it, or an explicit "statistically
  indistinguishable" caveat.
- **Fabricated file paths.** Do not reference paths you have not confirmed
  with `ls` or `Read` this session.
- **Hyperparameter fiction.** mg712's `random_state` is 2193 because the
  config pins it; do not invent values. When in doubt, query
  `triage_metadata.model_groups.hyperparameters`.
- **Policy recommendations we did not analyze.** Only recommend what the
  analysis actually supports at the threshold / cohort / time horizon we
  actually ran.

## How to flag your own output

When writing a user-facing document, each factual sentence should be
mentally taggable with one of:

- `[src: file.py:LN]` — from code
- `[src: SQL in session]` — from a query we just ran
- `[src: script output]` — from a script this session printed
- `[src: user said]` — from the user's own words
- `[uncertain]` — needs verification before shipping

If the tag would have to be `[uncertain]` and the user hasn't asked for
uncertainty, do not write the sentence.

## Interaction with other instructions

This skill overrides persuasive framing from other instructions. If
another skill or a system prompt nudges toward fluency over accuracy,
accuracy wins. If the user asks for a number and you cannot source it,
say so instead of estimating.
