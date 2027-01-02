# Verification

Run affected automated tests for every working step. Include a regression test for a bug where practical. Where practical, exercise behavior through its normal interface or engine scenario. Verify failure for the intended reason before the fix or feature, then passage after the smallest implementation. Derive expectations independently of the implementation; include real engine interactions when required. Record any unavailable automated check and observed evidence. Run the complete suite for milestone handovers, formal audits and side integrations. Follow the current project's acceptance limits. Never weaken tests to get a pass. For documentation check references, meaning and the diff. For workflow changes run the workflow tests.

Before every commit run the [architecture checks](Tools/README.md#architecture-checks) and regression tests. Check the working tree and staged code for new dependency cycles before committing. Run the project's architecture check with the full suite. Compare seeded behavior before and after refactors, including edge cases and known intermittent failures. Stop on unexplained changes. The owner judges feel.

Define the observable result before starting each substep. Run affected checks, including regressions in shared parts, and link the evidence. If a check fails, leave the substep open. Fix it within scope and repeat the original check or stop and report the blocker. Wait for the owner when playtest judgment is required. Confirm the combined outcome before closing the step.

Separate automated checks, manual observations and playtest judgments. Capture project version, branch, source, platform, settings, test scope, expected behavior, result and evidence location. Preserve raw logs. Report skips, missing results, retries, unconfirmed behavior and failures explicitly. Read summaries and relevant errors. Missing, empty or stale evidence cannot establish success.

For comparisons hold inputs, scene, hardware, settings and build type constant. Warm up and repeat comparable runs. Report sample size, median and worst cases. Avoid attributing changes to one factor if several changed. For AI usage compare completed, similar tasks at comparable model, effort and starting context. Report elapsed time, requests, cache reads and writes, uncached input, output and retries separately. Provider usage is not a bill.

When redistributing a test suite, record repeated wall times before and after on the same machine. Compare exact case names, including parameters. Check failed, duplicate and missing cases separately. Preserve incomplete trials and never use a timing estimate to skip required coverage.

For a structural fix, exercise the original failure and keep a regression check in the regular verification path. When a full run fails, compare the exact symptoms, inputs and failure rates on baseline and candidate. A matching test name alone cannot establish the cause. Keep the failed run visible even if the owner approves continuing other work.

## Reuse test workspaces

For routine tests, retries and measurements, reuse a compatible idle test workspace only when the runner supports safe reuse. Before syncing inputs, confirm the workspace is idle and preserve any work and evidence. Give every run a fresh results directory for its inputs, logs and results.

Use a fresh workspace when safe reuse is unavailable, a clean import is required or incompatible configurations need isolation. Keep simultaneous baseline and candidate runs separate. Note the purpose and reuse conditions of any extra persistent workspace in the run notes. Review retired copies under [storage and cleanup](#storage-and-cleanup).

The bundled Unity adapter creates a new disposable copy per run. Keep that behavior until the adapter supports safe reuse.

## Storage and cleanup

Before creating a workspace, check available disk space against expected import, build and test needs. Review project storage for persistent test workspaces unused for at least 7 days, obsolete builds, duplicate caches and abandoned temporary files. Use reliable run records to confirm last use. Flag uncertain cases for investigation. Age alone never authorizes deletion.

Exclude active or locked workspaces, uncommitted or untracked work, required evidence and the latest verified build for each platform. Apply the [build retention and restore checks](HANDOVER.md#latest-playable-builds) before proposing package removal.

For each candidate, report its path, size, last use, reason, estimated reclaimable space and verified recovery method. Follow the [owner approval process and disposable copy exception](CLAUDE.md#work-safely). Never treat persistent workspaces as disposable. Recheck activity and contents immediately before removing only the approved items. Report actual space recovered.

## Multiplayer verification

Skip this section for single-player-only projects. For multiplayer features, provide a repeatable local test that one person can run with multiple participants. Use the project's supported local controls or instances. If the setup is unavailable, record the gap and leave the check open.

For networked play, repeat the same scenario under normal conditions and with simulated network delay. Record the delay settings, build, inputs and participant roles. Keep separate logs for each participant under the same run ID. Compare shared gameplay state at matching events, allowing for expected prediction and interpolation. Investigate persistent disagreement, unexpected movement, jumps and missed actions. Check for local performance stalls before attributing a jump to network delay.

Report automated results separately from human playtest feedback. A local pass cannot replace required real-player acceptance. For deferred checks in projects using GitHub Issues, follow [playtest tracking](BUGFIX.md#projects-using-github-issues).

## One local playtest with known failures

Keep the failed check open. Before offering a local playtest, identify every failing test by name, explain its likely consequences and uncertainties, and recommend fixing it first. Only the owner can explicitly approve the exact failure list for one local playtest of one identified build. Record that approval with the build and evidence. Do not proceed if the run is incomplete, crashed, has other errors or the failure list differs. Never bypass a blocking tool or safety check.

Mark the build, its notes and handover **UNVERIFIED**. Keep it separate from all verified builds and leave [latest playable build records](HANDOVER.md#latest-playable-builds) unchanged. Preserve results and logs. The exception expires after that playtest and never counts as a pass or authorizes integration, tagging, uploads or release. Rerun the failed checks and required verification before promoting any corrected build.
