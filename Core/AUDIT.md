# Milestone review

Run this review at every milestone handover before requesting PASS, including repeat handovers after FAIL.

Record the commit, working tree state, current scope, owner feedback and acceptance criteria. Inspect complete test results and source provenance. Review regressions, movement and input, save compatibility, build sizes, performance targets, licensing, AI disclosures, debug content and sensitive data. Check target devices where available. Identify duplicated caller logic, exposed internals and hard-to-test behavior. Prioritize by demonstrated impact, smallest useful interface change, migration and regression cost.

Save the architecture report with the reviewed commit and milestone. Compare against the previous milestone and last failed handover. Identify missing baselines. Review new, persistent and resolved cycles, excessive size, duplication, coupling, readability and test isolation. Record uncovered areas, evidence, regression risk and small proposed fixes. Carry unresolved debt forward until verified or explicitly retired.

Give reproducible findings in priority order with evidence, impact, proposed fixes and missing verification. Separate review from implementation. Report whether the work is ready for the owner's playtest. Only the owner grants PASS.

Compare current project guides, design references, milestone status, decisions, change records and any local notes against the implemented behaviour, build and playtest evidence. Check links, open questions and issue status. Label older experiments and playtests as history. Record coverage, discrepancies, evidence and unchecked areas in the review. Carry unresolved findings into the handover and verify approved corrections.

At a routine milestone review, record the previous audit baseline, changed areas, affected dependencies and unresolved findings. At Alpha, before release or when the owner requests a full audit, cover the entire tracked project. State the scope and any missing evidence.
