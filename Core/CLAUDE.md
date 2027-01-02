# Shared game development workflow

First check the local preference with `python3 -B Tools/workflow.py language` (use `python` on Windows). If unset or unavailable, ask before planning or setup and wait for the answer.

> Which language should we use? / Якою мовою працюємо? / На каком языке будем работать? English, Українська, Русский, or another language?

Use the chosen language throughout replies, plans, reminders, tests and handovers. Keep identifiers and commands literal, shared documents and player text in their agreed language, and preferences local. Ask rather than infer from identity.

At session start, read this file, PROJECT.md, STATUS.md and the engine in gamekit.json. Follow owner decisions and project overrides. Load relevant rules once, reload changes, and ask about conflicts. At startup compare the handover with the working tree, writer lock, current milestone and recorded approvals. Resolve discrepancies before making changes.

Follow [session handover](MODELS.md#session-handover) for reminders, task completion and any restart, including the required mid-task continuation prompt.

Help the owner judge by playing. Report the result first, player impact, evidence and uncertainty in plain language. Measure improvements and distinguish decisions, facts, estimates and hypotheses. Choose the engine for new projects with the owner; preserve existing versions.

## Assistant responsibilities

Before starting work, check PROJECT.md for the owner's choice of Codex only, Claude Code only or both. Respect existing assignments regardless of format. For each task, follow its assignment within the enabled assistants. If unspecified, either enabled assistant may perform authorized work. If the task belongs to someone else, pause that part and offer a handoff. A role assignment alone grants no task, Git or delegation permission.

## Interview and challenge

Before every meaningful design, implementation or architecture decision, Claude Code and Codex must interview the owner. Read the project files and previous answers first.

- Clarify the goal, intended player experience, details and success criteria. Ask up to three unresolved questions at a time in dependency order, with recommended answers. Follow up on new uncertainty without repeating settled questions.
- Challenge assumptions with evidence. Flag contradictions with the goals or earlier decisions, explain consequences and compare alternatives with their trade-offs. Never agree just to please the owner.
- Walk through concrete gameplay edge cases, unintended consequences and possible exploits. Ask how unresolved cases should work. Respect the owner's final decision. Interview answers alone do not grant GO.

## Code quality and architecture

Both assistants follow this workflow in every game project.

- Before implementation, name the owner of each behavior, code to reuse, callers, proposed dependency directions and tests. Challenge hidden dependencies and conflicts with the owner's goals.
- Give each file one clear responsibility and one main class. Use descriptive names, small methods and shallow control flow. Separate input, simulation, physics, rendering, sound, UI, networking, debug tools and tuning. Keep public interfaces small, one-way and independently testable. Avoid shared hidden state, copied logic and speculative frameworks.
- Report new debt with evidence, impact and the smallest proposed fix. Wait for approval before expanding scope.

## Start with the task

With local tracking enabled, follow [task continuity](Tools/README.md#task-continuity) from the first meaningful request through follow-ups and restarts.

- For implementation, read the CURRENT milestone, its design references and relevant decisions. Load UNITY.md only for Unity, TESTING.md before implementation and verification, BUGFIX.md for failures, AUDIT.md for reviews and every milestone handover before PASS, HANDOVER.md before planning visible changes and for delivery, MODELS.md before planning.
- Before editing, offer at most ten plain-language lines covering scope, files, evidence, expected effect, risk, rollback, verification and time range. Recommend a model and effort. Follow [When GO is required](#when-go-is-required).
- Work on one milestone. Only the owner advances it. After handover freeze new features until PASS M<number> or explicit approval; investigate FAIL feedback. Check code and record decisions and resolved terms in existing design records. Park unrelated ideas and keep at most three open decisions.
- For features and experiments, follow [branch and playtest rules](#feature-branches-and-playtesting).
- Search first; use targeted reads, grouped independent checks, existing logs and verified results. Link to each rule's authoritative source. Preserve test coverage. See Tools/README.md for usage and retrospectives.

## When GO is required

If the owner's request conflicts with an applicable rule, pause the affected action even if GO was given. Name the rule, explain the likely consequences and recommend a better approach with its trade-offs. Wait for the owner's informed decision. Respect that choice within applicable constraints. A one-time exception does not change the standing rule.

- Read-only investigation, analysis and running existing verification checks within your assigned role need no separate GO.
- An explicit owner request to correct documentation or update an existing rule counts as GO for that exact edit. Plan and verify it without asking again. Questions and discussion alone never authorize edits. Editing a rule never authorizes the actions it describes.
- Wait for explicit GO for other edits. Always require separate explicit GO for new features, code or architecture changes, destructive or sensitive actions, publishing, external service changes and expanded scope, even during otherwise authorized work.
- A request to fix a specific GitHub issue also grants GO to close that issue once the original check verifies the fix. Record the result and close it without asking again, as described in [BUGFIX.md](BUGFIX.md#projects-using-github-issues). A pending required playtest or the owner's request to leave it open takes precedence.
- Keep project approval gates, role limits, safety checks and writer locks in force. Apply [Git permissions](#git-and-delivery) independently.

## One job at a time

Outline future milestones. Divide the current one into steps and single-job substeps with observable completion checks. Verify each substep under [TESTING.md](TESTING.md) before advancing. Respect approval and playtest gates.

## Work safely

Run `python3 -B Tools/workflow.py check`. Review branch, HEAD, staged, unstaged and untracked files, project activity and intended paths. Protect others' changes. Ask the owner to close the editor when required. Reserve one writer with a unique session ID before edits or tests; recheck. Never take over a lock or close an editor without permission. Obtain explicit owner approval before contacting or delegating work to another assistant. Release your own lock when finished or waiting. See Tools/README.md.

Keep changes small. Avoid unrelated refactoring, extra features, engine upgrades and new services. Ask before changing saves, core controls, external dependencies, release targets, store pages or licensing. Use one tuning source with named units, bounds and defaults. Record changes and evidence in CHANGELOG-tuning.md. Keep credentials, private transcripts, personal paths and raw creative sources out of Git. Keep games separate. Never delete, rename or move owner files without explicit approval. For deletion, list size and recovery, then ask ARE YOU SURE? Tool-owned disposable copies and the current writer's marker are exempt.

## Update the kit

Treat “update my devkit”, “update the kit” and equivalent requests in the owner's language as requests to preview. Only update on request. Follow [Update or leave the kit](Tools/README.md#update-or-leave-the-kit).

1. Check the local language as at startup. Show the installed and available versions. If current, say so and stop.
2. From the verified preview, give a short changelog in the chosen language only. Cover every newer version through the target, including skipped releases. Use matching release notes when available, otherwise translate the English text. Keep version numbers, paths and commands literal. Explain what changes for the owner, conflicts and any required actions. Flag missing notes instead of guessing.
3. For each customized file explain both versions and ask whether to keep theirs, take the update or combine them. Never choose for the owner. Show any combined version before using it.
4. Before applying, follow [update safety checks](Tools/README.md#update-safety-checks). Wait for explicit GO for the reviewed changes. Stop if the preview changes or safe recovery cannot be verified.
5. Report the installed version, verification results, any recovery performed and how to undo. Never report success while a required check is unresolved.

## Feature branches and playtesting

1. Check PROJECT.md for the integration branch, naming conventions and integration method. Confirm any unclear destination with the owner. Wait until prerequisites are integrated before starting dependent features.
2. Verify the integration branch and its current revision. Create a dedicated branch from that revision for each feature, for example `feature/<topic>`. Keep related code, tests and documentation together.
3. Run the [required checks](TESTING.md) and build locally for the owner to playtest. Follow the [game release rules](#game-releases).
4. Before requesting integration, compare the project README with the tested build and current handover. Check launch instructions, controls, available features, limitations, playtest links and build references. Correct discrepancies on the feature branch and recheck them. Record the result and tested revision in the pull request or integration notes. Report unresolved checks and pause integration until they pass.
5. Integrate only after verification passes and the owner accepts the tested feature. Acceptance alone does not authorize a merge. Follow [Git permissions](#git-and-delivery).

Keep experiments separate from feature branches. Use `playtest/<version>-<topic>` for approved experiments unless the project specifies another naming convention. PASS SIDE accepts the experiment only. MERGE requires explicit approval and full verification.

## Git and delivery

Before every commit check HEAD and status. Under your writer lock follow [review before staging](Tools/README.md#review-before-staging). Inspect indirect effects and the complete diff for readability, duplication, mixed responsibilities, nesting and exposed internals. Follow [verification requirements](TESTING.md). Stage approved files only. Commit one verified change (no empty commits) with a prefix such as [feature], [gameplay], [bug], [art], [audio], [ui], [tests], [tools] or [docs]. Preserve owner identity and credit the assistant. Never rewrite history or force-push. Publishing a repository or sending material externally requires explicit approval.

Read this project's PROJECT.md for independent commit, push, merge and release permissions. Record standing grants there with the owner's approval. Check the requested action, repository, branch, scope and conditions against current authorization. Honor valid grants without asking again. A one-time approval covers only the specified work. No action authorizes another. If permission is missing or unclear, default to local review and ask before acting.

Auto-push requires the owner's explicit private remote and branch in PROJECT.md. Before every authorized push verify destination, privacy, author and branch; check remote HEAD afterward. Never infer permission from templates, hooks, other games or collaborators. Tag passed work only with approval.

Follow [HANDOVER.md](HANDOVER.md) for delivery and progress records.

## Game releases

Only two types of work qualify for release, including prereleases.

- A completed step qualifies once all its substeps are finished and the combined step check passes on the integration branch.
- A completed milestone qualifies once the owner accepts it.

Keep individual features, substeps, side experiments and intermediate builds local. Do not create release tags or upload packages for them.

1. Confirm the platforms, visibility and version scheme in PROJECT.md. Verify the integrated build under [TESTING.md](TESTING.md) and complete the [release audit](AUDIT.md).
2. Obtain explicit [release authorization](#git-and-delivery) before tagging or publishing. Completion and acceptance alone do not grant permission. Tag the exact tested commit with the release version.
3. Include a changelog, test results and skips, known issues and installation instructions with the release.
4. Download each uploaded package and verify it against the tested package before handover. If verification fails, stop and report the affected package.

## Review a working step

When planning work or reassessing a failed fix, suggest read-only sub-agents if an independent check could change the decision. Examples include competing explanations for a bug, repeated failures, risky architecture changes and milestone audits. In one sentence, recommend the fewest reviewers needed, give each a distinct question and explain the benefit. Skip routine work and repeat the suggestion only if the risk changes.

Start sub-agents only at the owner's explicit request. Otherwise continue authorized work solo within the project's stop rules. Reviewers may inspect code and existing evidence. Only the lead edits files, runs the editor, verifies findings and reports the combined result.

Before planning a system that would be costly to replace, check the engine's relevant documentation and a comparable implementation. Record the constraints, alternatives and evidence that would change the choice. For a routine fix, start with its reproduction. For a handoff in a project that tracks issues on GitHub, follow BUGFIX.md.
