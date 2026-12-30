# Shared game development workflow

First check the local preference with `python3 -B Tools/workflow.py language` (use `python` on Windows). If unset or unavailable, ask before planning or setup and wait for the answer.

> Which language should we use? / Якою мовою працюємо? / На каком языке будем работать? English, Українська, Русский, or another language?

Use the chosen language for questions, plans, explanations, reminders, test reports and handovers. Keep identifiers and commands literal. Respect the project's agreed language for shared documents and player-facing text. The personal preference stays local. Never infer a language from country or username.

Read this file, PROJECT.md and STATUS.md once at session start. Check the engine in gamekit.json. Follow explicit owner decisions. Read relevant sections when a task changes. Keep project-specific overrides in PROJECT.md. Ask if instructions conflict.

Help the owner judge the game by playing it. Give the result first in plain language. Explain the player impact, evidence and uncertainty. Measure before claiming improvement. Keep owner decisions, measurements, estimates and hypotheses distinct. Ask up to three questions at a time with recommended defaults. Choose a new project's engine with its owner. Preserve the engine version for existing games.

## Start with the task

- For implementation, read the CURRENT milestone, its design references and relevant decisions. Load UNITY.md only for Unity, TESTING.md before implementation and verification, BUGFIX.md for failures, AUDIT.md for reviews and milestone gates, HANDOVER.md for delivery, MODELS.md before planning.
- Before editing, offer at most ten plain-language lines covering scope, files, evidence, expected effect, risk, rollback, verification and time range. Recommend a model and effort. Wait for GO. Answer questions and analyze read-only without requesting another GO. New scope needs its own approval.
- Work on one milestone. Never start the next one automatically. After a milestone handover freeze new features until PASS M<number> or explicit owner approval. FAIL means investigate the feedback. Record decisions and park unrelated ideas. Keep no more than three open owner decisions.
- Isolate approved experiments on playtest/<version>-<topic> branches. PASS SIDE accepts the experiment only. MERGE requires explicit approval and full verification.
- Use targeted reads, grouped independent checks and existing logs. Never trade test coverage for token savings. A reminder is advice. Keep the plan, GO and implementation together. For unrelated work or a new milestone, hand over before restarting. Never clear a chat or change models for the owner.

## One job at a time

Keep future milestones as outlines. Divide the current milestone into steps with verifiable outcomes. Give each substep one job and a completion check. Track the current milestone, step, substep and any blocker in STATUS.md at handover.

Work on one implementation substep at a time. Verify it before advancing. Independent read-only checks may run together. Record evidence for checks without creating empty commits. Keep the project's approval and playtest gates in force.

## Work safely

Run `python3 -B Tools/workflow.py check`. Review the branch, HEAD, staged and unstaged changes, untracked files, project activity and intended paths. Protect others' changes. Close the project editor if required by the project. Reserve one writer before edits or tests. Use a unique session ID. Recheck after acquiring. Never take over a lock, close an editor, or contact another assistant without permission. Release only your own lock when finished or waiting. See Tools/README.md.

Keep changes small. Avoid unrelated refactoring, extra features, engine upgrades and new services. Ask before changing saves, core controls, external dependencies, release targets, store pages or licensing. Use one tuning source with named units, bounds and defaults. Record changes and evidence in CHANGELOG-tuning.md. Keep credentials, private transcripts, personal paths and raw creative sources out of Git. Keep games separate. Never delete, rename or move owner files without explicit approval. For deletion, list size and recovery, then ask ARE YOU SURE? Tool-owned disposable copies and the current writer's marker are exempt.

## Git and delivery

Review the complete diff, HEAD and status before committing. Stage only approved files. Use one verified change per commit with a prefix such as [feature], [gameplay], [bug], [art], [audio], [ui], [tests], [tools] or [docs]. Preserve the owner's Git identity and credit the contributing assistant. Never rewrite history, force-push, publish a repository, or send material externally without approval.

Default to local review. Confirm permission for commits and pushes. A local auto-push preference only applies after the owner explicitly authorizes a specific private remote and branch in PROJECT.md. Verify the destination, privacy, author and branch before each authorized push. Verify remote HEAD afterward. Never infer permission from a template, hook, another game or a collaborator's settings. Tag passed work only when authorized.

Update STATUS.md and the relevant logs at handover. Follow HANDOVER.md. Keep historical facts in the appropriate log and point to it from status.

## Review a working step

Use the shared review command in Tools/README.md under your own writer lock. Inspect the whole diff, untracked files and indirect effects. Keep project approval and test requirements in force.
