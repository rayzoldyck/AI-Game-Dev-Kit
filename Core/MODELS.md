# Model and session choices

For each task, check which models and reasoning settings the owner can use. Recommend the least expensive combination that can handle the risk. Reserve high-token models and high reasoning effort for complex or high-risk work only. The examples below depend on availability. Only the owner changes settings.

| Task | Codex | Claude Code | Starting effort |
|---|---|---|---|
| Routine questions, edits and summaries | Lightweight | Haiku | Low |
| Normal development | General coding model | Sonnet | Medium |
| Complex architecture, difficult physics or debugging, major audits | Strong reasoning model | Opus | High |

Record preferred available names in PROJECT.md. End each plan with a model and effort recommendation and one short reason. Use “Before GO, set model … and effort …” only when [separate GO is required](CLAUDE.md#when-go-is-required). State the observed settings if they differ. Recheck official guidance when capabilities change. Use project evidence to review choices.

Before recommending a stronger model or higher effort, explain the specific difficulty or risk. Chat length or cached context alone never justifies either. When the demanding work ends, recommend switching back to the level needed for the next task. A model switch may rebuild cached context. Avoid claiming savings without measurements. Reassess failed approaches and follow BUGFIX.md.

## Session handover

Keep planning, GO, implementation and verification together. Continue this chat for related follow-ups, corrections and reviews of related rules. Never interrupt approved work solely to restart. Only the owner clears chats or changes settings.

At the end of a verified task, give one short recommendation based on what comes next. For independent work, recommend a fresh session when project records provide enough context. If the next task is unknown, explain when each choice makes sense and ask before planning it.

Token reminders are advisory. Assess the next task in the normal reply. At the first level consider a fresh session for unrelated work. At the second, recommend one if little context will carry over to an independent task. At high context usage, recommend restarting at the next safe stopping point after handover.

Before a new milestone, major audit or change of implementer (including switching between Codex and Claude Code), hand over and recommend a fresh session. For any restart, save decisions, exact owner feedback, approvals and unfinished work. Ask the owner to open a new Codex chat or use `/clear` in Claude Code. For these transitions and complex unrelated tasks, provide a copyable prompt with the task, required files, verified state, unresolved issues, next authorized action, recommended model and effort.

Whenever the owner asks to clear or restart mid-task, or you recommend it, always give a ready-to-paste continuation prompt in one code block before the switch. Fill it in with the current goal, project and relevant files, exact approved scope and exclusions, decisions, completed work, uncommitted changes, checks run and pending, blockers and the next authorized action. Include branch, revision, active jobs and lock status when relevant. Tell the next session to verify live state before resuming, preserve existing work and approvals, and ask only about unresolved decisions. Omit secrets. If both prompt rules apply, combine the details in one prompt.
