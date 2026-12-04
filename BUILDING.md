# How this was built

I built this with Claude Code, Anthropic's AI coding tool. I made the decisions and checked the results, and Claude Code wrote most of the code. It happened in two stages. The first version, in 2026, served one university's undergraduate program reviews. When those reviews ended, I had this generic version rebuilt from that code so any college could run it.

A few practices did most of the work, and they would apply to anyone building something similar.

Agree on the design before any code. For the generic version, Claude restated my constraints and open questions in writing, and nothing was built until I confirmed them. That step caught a real mismatch: I wanted a template other schools could copy, while the first plan was closer to a configurable copy of the original.

Write each test before the code it checks, and watch the important checks fail once. The two guardrails that matter most, the placeholder email and the state baseline, were broken on purpose to confirm they stop the run. A check that has only ever passed proves that it runs, not that it works.

Check against live data, not only test tables. Checks against live data turned up four problems the test tables never would have. BLS refused the projections download without a contact email. Projections Central has no Hawaii rows. The state file writes Alabama's code as `1` instead of `01`. The state download link carries a temporary token that was appearing in the log. Each one now has a fix and a test.

Compare the new version with the old one. I ran the generic version for the original university and compared it with that university's last workbook. All 249 field-occupation rows matched on every figure the data update should not have changed: awards, national and metro jobs and wages, state growth, and the summary wages. Only national growth and openings differed, because the old workbook used the 2024-34 projections and BLS had since released 2025-35.

Keep personal details out of the repository. Each school's settings, including its contact email, stay in a file that git ignores. Every commit was checked for personal email addresses and local file paths before it was pushed.
