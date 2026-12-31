# Handover

Keep STATUS.md under 40 lines with current version, milestone, playtest status, verified work, unresolved issues, links and next authorized action. Update CHANGELOG.md, DECISIONS.md, tuning and disclosure logs when relevant. Record origin, license, modifications and shipping status for player-visible AI content. No store submission or public communication without approval.

Plan captures before editing. Show each verified visible fix, feature, tuning, UI or art change in chat. For fixes and adjustments capture the original case first, then repeat with the same inputs, camera and seed where possible. Label before and after. Explain any missing baseline. For features show the action and outcome.

Use screenshots for static changes, a looping GIF for simple actions or a short video for motion and timing. Fall back to labeled frames. Capture only the running game, identify editor footage and keep capture code in temporary copies. Preserve uniquely named files privately outside the repository. Inspect the result, embed it with a caption when supported and link the file in chat and at delivery. If blocked, explain why and give steps to see the change. Keep required tests and report intermittent failure rates. Use tests or measurements for invisible work.

At milestone delivery capture a real screenshot from a running player outside the repository. Preserve previous screenshots, test logs and passed builds. Update optional linked notes. Keep detailed reports outside the game assets.

Tell the owner what changed, what was tested, what they should try with exact controls, values worth adjusting, known problems and what remains untested. Ask for PASS M<number> or FAIL with feedback only when a milestone is ready. Record current Git state and remote verification if authorized. Workflow-only delivery needs no playtest.

Record the source version and last playable build separately. Before cleaning old packages, preserve the current build, the last playable build and active playtests. Verify the archived files against their checksums and test a restore into a separate location before proposing removal. Follow the owner's deletion approval process.
