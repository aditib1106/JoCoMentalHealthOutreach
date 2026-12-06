# Jail MH 2 — project rules for Claude

## Highest priority: ground every claim in real code or real output

Before writing ANY slide text, footnote, policy recommendation, caveat,
future-work item, README section, report body, or sentence that asserts
what this project did, found, or recommends — invoke the
**grounding-check** skill at `.claude/skills/grounding-check/SKILL.md`.

If a sentence cannot be traced to a committed file at a specific line, a
SQL query whose output the user has seen, a script this session printed,
or a direct quote from the user — do not write it. Say "I'd need to
check" or ask for a lookup. **Silence beats fabrication.**

Past failures to never repeat:
- Inventing methodology the code does not implement (e.g. the fictional
  "SD as a tie-break" selection step).
- Treating rounded mean gaps as A>B claims without a significance test.
- Referencing files, functions, columns, or hyperparameter values not
  confirmed by `ls`, `Read`, `grep`, or a DB query this session.
- Softening or embellishing policy recommendations beyond what the
  precision@100 / 30-split analysis actually supports.

Open `.claude/skills/grounding-check/SKILL.md` for the full five-step
check and the specific past-failure list.

## Attribution

Commit messages and PR descriptions for this project do NOT include any
"Co-Authored-By: Claude" line and do NOT include any "Generated with
Claude Code" footer. The work is attributed to the user alone.
