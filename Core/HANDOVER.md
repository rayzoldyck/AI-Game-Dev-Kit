# Handover

Keep historical facts in the relevant logs and link them from STATUS.md. Keep STATUS.md under 40 lines with current version, milestone, step, substep, blockers, playtest status, verified work, unresolved issues, links and next authorized action. Update CHANGELOG.md, DECISIONS.md, tuning and disclosure logs when relevant. Record origin, license, modifications and shipping status for player-visible AI content. No store submission or public communication without approval.

Plan captures before editing. Show each verified visible fix, feature, tuning, UI or art change in chat. For fixes and adjustments capture the original case first, then repeat with the same inputs, camera and seed where possible. Label before and after. Explain any missing baseline. For features show the action and outcome.

Use screenshots for static changes, a looping GIF for simple actions or a short video for motion and timing. Fall back to labeled frames. Capture only the running game, identify editor footage and keep capture code in temporary copies. Preserve uniquely named files privately outside the repository. Inspect the result, embed it with a caption when supported and link the file in chat and at delivery. If blocked, explain why and give steps to see the change. Keep required tests and report intermittent failure rates. Use tests or measurements for invisible work.

At milestone delivery capture a real screenshot from a running player outside the repository. Preserve previous screenshots, test logs and passed builds. Update optional linked notes. Keep detailed reports outside the game assets.

Tell the owner what changed, what was tested, what they should try with exact controls, values worth adjusting, known problems and what remains untested. Ask for PASS M<number> or FAIL with feedback only when a milestone is ready. Record current Git state and remote verification if authorized. Workflow-only delivery needs no playtest.

## Latest playable builds

Keep the current source revision separate from the latest verified playable build for each platform. Use the project's configured build locations. Keep candidates separate from working builds. Before handover, verify the actual path and follow the proposed launch instructions on the target platform. If verification fails or is unavailable, report the gap and leave the working build and its entry intact.

Whenever you deliver a verified playable build, update that platform's entry in STATUS.md and every relevant playtest guide. Record the platform, version, tested commit, project-relative path or authorized link, verification result and evidence link. Identify any uncommitted changes in the evidence. Include verified launch steps in the guides. Keep earlier results linked to their original builds.

Before cleaning old packages, preserve the current build, the last playable build and active playtests. Verify the archived files against their checksums and test a restore into a separate location before proposing removal. Follow the owner's deletion approval process.

## Validate before completion

Before marking a task complete, run the [workflow review](Tools/README.md#review-before-staging). It prints STATUS.md and checks the evidence you give it. It does not judge what the records say, so read them yourself and confirm each point:

- STATUS.md names one clear next authorized action. Waiting, a refusal or finished work is not an action.
- Every condition, exclusion and missing approval for that action stands beside it.
- STATUS.md, MILESTONES.md and DECISIONS.md agree about the current milestone and every GO and PASS.
- Links in AGENTS.md, CLAUDE.md, PROJECT.md and STATUS.md open the right file and section.
- The branch, revision, working tree, and test and build evidence match what is recorded.

Correct a record from evidence or ask the owner.

Follow each assistant's documented startup sequence. Confirm Codex and Claude Code can recover the same decisions, approved scope, exclusions, unfinished work and next authorized action within their respective roles. Preserve customized formats and languages. Check meaning without requiring fixed headings or rewriting owner records.

Identify missing information, broken references and contradictions by file. Distinguish unknowns from confirmed errors. Report unresolved gaps and keep the task open if required evidence is missing or inconsistent. Never infer approval from progress.
