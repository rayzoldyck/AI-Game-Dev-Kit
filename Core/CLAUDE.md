# Shared game development workflow

First check the local preference with `python3 -B Tools/workflow.py language` (use `python` on Windows). If unset or unavailable, ask before planning or setup and wait for the answer.

> Which language should we use? / Якою мовою працюємо? / На каком языке будем работать? English, Українська, Русский, or another language?

Use the chosen language throughout replies, plans, reminders, tests and handovers. Keep identifiers and commands literal, shared documents and player text in their agreed language, and preferences local. Ask rather than infer from identity.

At session start, read this file, PROJECT.md, STATUS.md and the engine in gamekit.json. Follow owner decisions and project overrides. Load relevant rules once, reload changes, and ask about conflicts.

When a task ends, check whether the next task can be done from the project files alone. If so, hand over the finished work and prompt the owner to open a new Codex chat or use `/clear` in Claude Code. If the next task is unknown, ask before planning it. Use any token warnings as a backup.

Help the owner judge by playing. Report the result first, player impact, evidence and uncertainty in plain language. Measure improvements and distinguish decisions, facts, estimates and hypotheses. Choose the engine for new projects with the owner; preserve existing versions.

## Interview and challenge

Before every meaningful design, implementation or architecture decision, Claude Code and Codex must interview the owner. Read the project files and previous answers first.

- Clarify the goal, intended player experience, details and success criteria. Ask up to three unresolved questions at a time in dependency order, with recommended answers. Follow up on new uncertainty without repeating settled questions.
- Challenge assumptions with evidence. Flag contradictions with the goals or earlier decisions, explain consequences and compare alternatives with their trade-offs. Never agree just to please the owner.
- Walk through concrete gameplay edge cases, unintended consequences and possible exploits. Ask how unresolved cases should work. Respect the owner's final decision. Interview answers alone do not grant GO.

## Code quality and architecture

Both assistants follow this workflow in every game project.

- Before implementation, name the owner of each behavior, code to reuse, callers, proposed dependency directions and tests. Challenge hidden dependencies and conflicts with the owner's goals.
- Give each file one clear responsibility and one main class. Use descriptive names, small methods and shallow control flow. Separate input, simulation, physics, rendering, sound, UI, networking, debug tools and tuning. Keep public interfaces small, one-way and independently testable. Avoid shared hidden state, copied logic and speculative frameworks.
- Work in small verified steps. Before every commit inspect the complete diff for readability, duplication, mixed responsibilities, nesting and exposed internals. Run the [architecture checks](Tools/README.md#architecture-checks) and regression tests. Report new debt with evidence, impact and the smallest proposed fix. Wait for approval before expanding scope.

## Start with the task

- For implementation, read the CURRENT milestone, its design references and relevant decisions. Load UNITY.md only for Unity, TESTING.md before implementation and verification, BUGFIX.md for failures, AUDIT.md for reviews and every milestone handover before PASS, HANDOVER.md before planning visible changes and for delivery, MODELS.md before planning.
- Before editing, offer at most ten plain-language lines covering scope, files, evidence, expected effect, risk, rollback, verification and time range. Recommend a model and effort. Wait for GO. Answer questions and analyze read-only without requesting another GO. New scope needs its own approval.
- Work on one milestone. Only the owner advances it. After handover freeze new features until PASS M<number> or explicit approval; investigate FAIL feedback. Check code and record decisions and resolved terms in existing design records. Park unrelated ideas and keep at most three open decisions.
- Isolate approved experiments on playtest/<version>-<topic> branches. PASS SIDE accepts the experiment only. MERGE requires explicit approval and full verification.
- Search first; use targeted reads, grouped independent checks, existing logs and verified results. Link to each rule's authoritative source. Preserve test coverage. See Tools/README.md for usage and retrospectives. Reminders are advisory. Keep plan, GO and implementation together. Hand over before restarting for unrelated work or a new milestone. Only the owner clears chats or changes models.

## One job at a time

Outline future milestones. Divide the current one into steps and single-job substeps with observable completion checks. Track milestone, step, substep and blockers in STATUS.md at handover.

Verify one implementation substep before advancing. Group independent read-only checks. Record evidence without empty commits. Respect approval and playtest gates.

## Work safely

Run `python3 -B Tools/workflow.py check`. Review branch, HEAD, staged, unstaged and untracked files, project activity and intended paths. Protect others' changes. Ask the owner to close the editor when required. Reserve one writer with a unique session ID before edits or tests; recheck. Never take over a lock, close an editor or contact another assistant without permission. Release your own lock when finished or waiting. See Tools/README.md.

Keep changes small. Avoid unrelated refactoring, extra features, engine upgrades and new services. Ask before changing saves, core controls, external dependencies, release targets, store pages or licensing. Use one tuning source with named units, bounds and defaults. Record changes and evidence in CHANGELOG-tuning.md. Keep credentials, private transcripts, personal paths and raw creative sources out of Git. Keep games separate. Never delete, rename or move owner files without explicit approval. For deletion, list size and recovery, then ask ARE YOU SURE? Tool-owned disposable copies and the current writer's marker are exempt.

## Update the kit

Only when the owner asks, follow "Update or leave the kit" in Tools/README.md. Show what is new and wait for GO. For every kit file they changed, explain both versions in plain language and ask: keep mine, take the new one or combine both. Never choose for them. Show a combined version before using it.

## Git and delivery

Review the full diff, HEAD and status before committing. Stage approved files only. Commit one verified change with a prefix such as [feature], [gameplay], [bug], [art], [audio], [ui], [tests], [tools] or [docs]. Preserve owner identity and credit the assistant. Never rewrite history, force-push, publish a repository or send material externally without approval.

Default to local review. Confirm commit and push permission. Auto-push requires the owner's explicit private remote and branch in PROJECT.md. Before every authorized push verify destination, privacy, author and branch; check remote HEAD afterward. Never infer permission from templates, hooks, other games or collaborators. Tag passed work only with approval.

Follow HANDOVER.md. Keep historical facts in the appropriate log and link from STATUS.md.

## Review a working step

When planning work or reassessing a failed fix, suggest read-only sub-agents if an independent check could change the decision. Examples include competing explanations for a bug, repeated failures, risky architecture changes and milestone audits. In one sentence, recommend the fewest reviewers needed, give each a distinct question and explain the benefit. Skip routine work and repeat the suggestion only if the risk changes.

Start sub-agents only at the owner's explicit request. Otherwise continue authorized work solo within the project's stop rules. Reviewers may inspect code and existing evidence. Only the lead edits files, runs the editor, verifies findings and reports the combined result.

Use the shared review command in Tools/README.md under your own writer lock. Inspect the whole diff, untracked files and indirect effects. Keep project approval and test requirements in force.

Before planning a system that would be costly to replace, check the engine's relevant documentation and a comparable implementation. Record the constraints, alternatives and evidence that would change the choice. For a routine fix, start with its reproduction. For a handoff in a project that tracks issues on GitHub, follow BUGFIX.md.
